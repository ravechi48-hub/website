"""
Import the Ravechi marketing price list (.xlsx) into the product catalogue.

    python manage.py import_price_list "MARKETING LIST.xlsx" --dry-run
    python manage.py import_price_list "MARKETING LIST.xlsx"

Safe to re-run: products are matched by SKU, so a newer list updates them in
place. Descriptions, public prices and stock status set in the admin are kept,
and nothing is ever deleted.

Images: each row's image link is downloaded and stored. It is downloaded again
only when the link in the list changes, and an image uploaded by hand in the
admin is never replaced. --no-images skips this step.

List prices go into Product.internal_price, which the public API never returns.
"""
import base64
import hashlib
import re
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen
from decimal import ROUND_HALF_UP, Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from openpyxl import load_workbook
from PIL import Image

from products.models import Brand, Category, Product

STATIONERY = 'Office Stationery & Books'
LAMINATION = 'Lamination Pouches'
PHOTO_PAPER = 'Photo Papers'
INKS = 'Inks'
PRINTING = 'Office Printing Solutions'
LABELS = 'Barcode Labels & Thermal Rolls'
PRINTERS = 'Printers'
TONERS = 'Toners & Cartridges'
ID_CARDS = 'ID Cards'
COMPUTERS = 'Computers & Peripherals'

INCL_GST = 'incl. GST'
GST_UNKNOWN = 'GST not stated in list'

MAKER_NAMES = {
    'hp': 'HP', 'canon': 'Canon', 'epson': 'Epson', 'brother': 'Brother',
    'ricoh': 'Ricoh', 'samsung': 'Samsung', 'pantam': 'Pantum', 'pantum': 'Pantum',
    'tvs': 'TVS', 'tvs-e': 'TVS', 'konica': 'Konica', 'kyocera': 'Kyocera',
}
PRINTER_TYPES = {
    'INK': 'Ink Printer', 'INK BW': 'Ink Printer (Black & White)',
    'LASER': 'Laser Printer', 'DOT MATRIX': 'Dot Matrix Printer',
    'BARCODE': 'Barcode Printer',
}
COLOURS = {'BK': 'Black', 'GREY': 'Grey'}


def text(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r'\s+', ' ', str(value)).strip() if value is not None else ''


def money(value):
    """A price as Decimal, or None for blanks, dashes and zeros."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return Decimal(str(value)).quantize(Decimal('0.01'), ROUND_HALF_UP)


def maker(value):
    return MAKER_NAMES.get(text(value).lower(), text(value))


def sku(prefix, *parts):
    # '+' is significant in model numbers; slugify alone would drop it
    return '-'.join([prefix, *(slugify(text(p).replace('+', ' plus ').replace('/', ' ')) for p in parts)]).upper()


def image_link(row):
    """The row's image: the last cell holding a web address, or a picture pasted in as data:image/..."""
    links = [c.strip() for c in row if isinstance(c, str) and c.strip().startswith(('http://', 'https://', 'data:image/'))]
    return links[-1] if links else ''


def image_source(link):
    """What Product.image_source remembers: the link, or a fingerprint of a pasted picture (too long to store)."""
    if link.startswith('data:'):
        return 'data:sha256,' + hashlib.sha256(link.encode()).hexdigest()
    return link


def item(code, name, category, price, note, brand='', specs=(), row=()):
    return {
        'sku': code, 'name': name, 'category': category, 'brand': brand, 'price': price, 'note': note,
        'specs': '\n'.join(f'{k}: {v}' for k, v in specs if v), 'image': image_link(row),
    }


def with_options(item_, label, options, note):
    """One product for a model sold in several colours or thicknesses (they share one picture).
    The public specs list the options; each option's list price goes in the staff-only note."""
    options = [(o, p) for o, p in options if o]
    item_['specs'] = '\n'.join(filter(None, [f'{label}: {", ".join(o for o, _ in options)}', item_['specs']]))
    prices = [p for _, p in options if p]
    item_['price'] = min(prices) if prices else None
    if len(set(prices)) > 1:
        note = f'{note}; ' + ', '.join(f'{o} {p}' for o, p in options if p)
    item_['note'] = note[:160]
    return item_


MAX_IMAGE_BYTES = 10 * 1024 * 1024
BROWSER = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'}


def _get(url):
    url = quote(url.strip(), safe=":/?#[]@!$&'()*+,;=%~")  # links pasted with spaces in them
    with urlopen(Request(url, headers=BROWSER), timeout=20) as response:
        return response.geturl(), response.headers.get_content_type(), response.read(MAX_IMAGE_BYTES + 1)


def _bing_choices(page_url):
    """A Bing image page link names Bing's own copy (thid) and the original picture (mediaurl).
    Bing's copy comes first: it is the picture that was chosen, while the original site may
    have moved it or send an 'image not available' picture instead."""
    query = parse_qs(urlparse(page_url).query)
    choices = [f'https://th.bing.com/th/id/{t}' for t in query.get('thid', [])]
    return choices + query.get('mediaurl', [])


def web_picture(data):
    """Turns pictures the site does not serve (AVIF, GIF, ...) into JPEG; JPG, PNG and WEBP pass through."""
    try:
        image = Image.open(BytesIO(data))
        if image.format in ('JPEG', 'PNG', 'WEBP'):
            return data
        out = BytesIO()
        image.convert('RGB').save(out, 'JPEG', quality=90)
        return out.getvalue()
    except Exception:  # not a picture at all: the storage reports it
        return data


def fetch_image(url):
    """Returns (bytes, None) or (None, reason). Follows Bing share links to the picture itself."""
    if url.startswith('data:'):
        try:
            data = base64.b64decode(url.partition(',')[2], validate=False)
        except ValueError:
            return None, 'pasted picture is damaged'
        return (data, None) if len(data) <= MAX_IMAGE_BYTES else (None, 'picture is over 10 MB')
    try:
        final, kind, data = _get(url)
    except Exception as error:  # any broken link only skips that product
        return None, str(error)[:80]
    if not kind.startswith('image/'):
        for choice in _bing_choices(final):
            try:
                _, kind, data = _get(choice)
            except Exception:
                continue
            if kind.startswith('image/'):
                break
    if not kind.startswith('image/'):
        return None, 'no picture behind the link'
    if len(data) > MAX_IMAGE_BYTES:
        return None, 'picture is over 10 MB'
    return data, None


def lamination(rows):
    variants, in_machines = [], False
    for row in rows:
        first = text(row[0])
        if first == 'SR.NO':
            in_machines = text(row[1]) == 'LAMINATOR MACHINE'
            variants = [text(c) for c in row]
            continue
        label = text(row[1])
        if not first or not label:
            continue
        if in_machines:
            yield item(sku('LAM', label), f'Laminator Machine {label}', LAMINATION, money(row[2]), GST_UNKNOWN, row=row)
            continue
        options = []
        for variant, cell in list(zip(variants, row))[2:]:
            if variant and money(cell):
                grade, colour = variant.split()
                options.append((f'{grade} {colour.title()}', money(cell)))
        if options:
            yield with_options(item(sku('LP', label), f'Lamination Pouch {label}', LAMINATION, None, '',
                                    specs=[('Size', label)], row=row), 'Available in', options, GST_UNKNOWN)


def printers(rows):
    for row in rows[1:]:
        brand, model, kind = maker(row[0]), text(row[1]), text(row[2])
        if not brand or not model:
            continue
        full = model if model.startswith(brand) else f'{brand} {model}'
        label = PRINTER_TYPES.get(kind, f'{kind.title()} Printer')
        yield item(sku('PRN', full), f'{full} {label}', PRINTERS, money(row[3]), INCL_GST,
                   brand, [('Model', model), ('Type', label)], row)


def photo_paper(rows):
    for row in rows[1:]:
        size, detail, pack = text(row[1]).replace('*', 'x').replace('A/', 'A'), text(row[2]), text(row[4])
        if not detail or detail.startswith(('GSM', 'PHOTO PAPER')):
            continue
        pack = re.sub(r'\s*SHT$', ' Sheets', pack).replace('PCS', 'Pieces')
        detail = re.sub(r'Sticker ?Sheet', 'Sticker Sheet', detail)
        words = [w if w in ('GSM', 'RC', 'PVC', '(IMP)') else w.title() for w in detail.split()]
        pretty = ' '.join(words)
        if size:
            pretty = f'Photo Paper {size} – {pretty}'
        yield item(sku('PP', size or 'card', detail, pack), f'{pretty} ({pack})', PHOTO_PAPER, money(row[3]),
                   GST_UNKNOWN, specs=[('Size', size), ('Type', detail), ('Pack', pack)], row=row)


CARTRIDGE_COLOURS = {'BK': 'Black', 'C': 'Cyan', 'M': 'Magenta', 'Y': 'Yellow'}


def cartridges(rows):
    """One product per model; colour sets such as TN263 BK / C / M / Y become one product."""
    sets = {}
    for new, colour in _cartridge_rows(rows):
        if not colour:
            yield new
            continue
        if new['sku'] not in sets:
            sets[new['sku']] = (new, [])
        sets[new['sku']][1].append((colour, new['price']))
    for new, options in sets.values():
        yield with_options(new, 'Colours', options, GST_UNKNOWN)


def _cartridge_rows(rows):
    brand = ''
    for row in rows:
        model, price = text(row[0]), money(row[1])
        if not model or model == 'MODEL':
            continue
        # a brand heading: price cell blank, or the brand repeated (as in the newer list)
        if price is None and (not text(row[1]) or text(row[1]).lower() == model.lower()):
            brand = maker(model)
            continue
        base, _, code = model.rpartition(' ')
        colour = CARTRIDGE_COLOURS.get(code.upper()) if base else None
        if colour:
            model = base
        kind = 'Drum Unit' if model.startswith('DR') else 'Cartridge'
        yield item(sku('CTG', brand, model), f'Compatible {kind} for {brand} {model}', TONERS, price, GST_UNKNOWN,
                   brand, specs=[('Compatible with', f'{brand} {model}'), ('Note', 'Compatible product, not an original manufacturer part')],
                   row=row), colour


def inks(rows):
    colours = []
    for row in rows:
        first = text(row[0])
        if first == 'Brand':
            colours = [text(c) for c in row]
            continue
        model = text(row[1])
        if not first or not model:
            continue
        brand = maker(first)
        options = [(COLOURS.get(c.upper(), c.title()), money(cell))
                   for c, cell in list(zip(colours, row))[2:] if c and money(cell)]
        if options:
            yield with_options(item(
                sku('INK', brand, model), f'Compatible Ink for {brand} {model}', INKS, None, '', brand,
                specs=[('Compatible with', f'{brand} {model}'),
                       ('Note', 'Compatible product, not an original manufacturer part')], row=row),
                'Colours', options, GST_UNKNOWN)


def keyboards(rows):
    for row in rows[1:]:
        brand, model, product = maker(row[1]), text(row[2]), text(row[3])
        if brand and model:
            yield item(sku('KBM', brand, model, product), f'{brand} {model} {product}', COMPUTERS, money(row[6]),
                       INCL_GST, brand, [('Model', model), ('Type', text(row[4])), ('Connectivity', text(row[5]))], row)


def labels(rows):
    for row in rows[1:]:
        model, kind = text(row[1]), text(row[3])
        if not model:
            continue
        size, _, rest = model.lower().partition('mm')
        qty, _, ups = rest.lstrip('x').partition(' ')
        name = f'Barcode Label {size} mm – {qty} pcs, {kind}' + (f' ({ups.upper()})' if ups else '')
        yield item(sku('BCL', model, kind), name, LABELS, money(row[2]), GST_UNKNOWN,
                   specs=[('Size', f'{size} mm'), ('Quantity', qty), ('Across', ups.upper()), ('Material', kind)], row=row)


ID_CARD_WORDS = {'pvc': 'PVC', 'id': 'ID', 'of': 'of', 'diffrent': 'Different'}


def id_cards(rows):
    for row in rows[1:]:
        label = text(row[0])
        if not label or label.upper().startswith('MODEL'):
            continue
        name = ' '.join(ID_CARD_WORDS.get(w.lower(), w.capitalize()) for w in label.split())
        yield item(sku('IDC', label), name, ID_CARDS, money(row[1]), GST_UNKNOWN, row=row)


LIST_WORDS = {'of': 'of', 'and': 'and', 'dairies': 'Diaries'}


def product_list(prefix, category):
    """A tab that is just product names and pictures, as in OFFICE STATIONARY."""
    def parse(rows):
        for row in rows:
            label = text(row[0])
            if not label or label.upper() in ('PRODUCT', 'PRODUCT IMAGE'):
                continue
            words = label.split()
            if label.isupper():
                words = [w.capitalize() for w in words]
            name = ' '.join(LIST_WORDS.get(w.lower(), w) for w in words)
            yield item(sku(prefix, name), name, category, None, '', row=row)
    return parse


# In the price list but taken off the website: never imported, and left alone by --prune
HIDDEN_SKUS = ('LP-F-C-225X350', 'LP-6X9-150X230', 'LP-75X105')

# SKU prefixes this command makes; only these are ever removed by --prune
LIST_PREFIXES = ('LP', 'LAM', 'PRN', 'PP', 'CTG', 'INK', 'KBM', 'BCL', 'IDC', 'OST', 'OPS')

SHEETS = {
    'Lamination Pouch': lamination, 'Printer': printers, 'PhotoPaper Glossy': photo_paper,
    'Cartridge': cartridges, 'Keyboard': keyboards, 'INK': inks, 'Barcode label': labels,
    'Id card': id_cards,
    'OFFICE STATIONARY': product_list('OST', STATIONERY),
    'OFFICE PRINTING SOLUTIONS': product_list('OPS', PRINTING),
}


def cell_value(cell):
    """A cell's value, or the address behind it when text such as 'Canon 790 INK' links to a picture."""
    link = getattr(cell, 'hyperlink', None)
    target = link.target if link is not None else None
    if target and not (isinstance(cell.value, str) and cell.value.strip().startswith(('http://', 'https://'))):
        return target
    return cell.value


def read_price_list(path):
    """Returns (items by SKU, warnings)."""
    book = load_workbook(path, data_only=True, read_only=False)
    tabs = {name.strip(): name for name in book.sheetnames}
    missing = set(SHEETS) - set(tabs)
    if missing:
        raise CommandError(f'Sheets not found: {", ".join(sorted(missing))}')

    items, warnings = {}, [f'Sheet ignored: {n}' for n in tabs if n not in SHEETS]
    conflicts = {}
    for tab, parse in SHEETS.items():
        # pad so short rows can be indexed safely
        rows = [tuple(cell_value(c) for c in r) + (None,) * 9 for r in book[tabs[tab]].iter_rows()]
        for new in parse(rows):
            old = items.get(new['sku'])
            if old is None:
                items[new['sku']] = new
                continue
            prices = conflicts.setdefault(new['sku'], {old['price']})
            prices.add(new['price'])

    for code, prices in conflicts.items():
        name = items[code]['name']
        if len(prices) == 1:
            warnings.append(f'Duplicate row merged: {name}')
        else:
            shown = ' / '.join(str(p) for p in sorted(p for p in prices if p))
            items[code].update(price=None, note=f'Conflicting list prices: {shown}')
            warnings.append(f'Conflicting prices, left blank: {name} ({shown})')
    warnings += [f'No price in list: {i["name"]}' for i in items.values() if i['price'] is None and i['sku'] not in conflicts]
    return items, warnings


class Command(BaseCommand):
    help = 'Import products from the marketing price list (.xlsx). Safe to re-run.'

    def add_arguments(self, parser):
        parser.add_argument('path')
        parser.add_argument('--dry-run', action='store_true', help='Show what would change without saving')
        parser.add_argument('--list', action='store_true', help='Print every product')
        parser.add_argument('--no-images', action='store_true', help='Do not download images')
        parser.add_argument('--prune', action='store_true',
                            help='Delete price-list products that are no longer in the list (products added by hand are kept)')

    def handle(self, *args, path, dry_run, no_images=False, prune=False, **options):
        try:
            items, warnings = read_price_list(path)
        except FileNotFoundError:
            raise CommandError(f'File not found: {path}')
        items = {code: i for code, i in items.items() if code not in HIDDEN_SKUS}

        created = updated = 0
        removed = []
        with transaction.atomic():
            categories = {n: Category.objects.get_or_create(name=n)[0] for n in {i['category'] for i in items.values()}}
            brands = {n: Brand.objects.get_or_create(name=n)[0] for n in {i['brand'] for i in items.values()} if n}
            existing = {p.sku: p for p in Product.objects.filter(sku__in=items)}
            for code, i in items.items():
                product = existing.get(code)
                if product is None:
                    product = Product(sku=code, is_quote_only=True)
                    created += 1
                else:
                    updated += 1
                product.name = i['name']
                product.category = categories[i['category']]
                product.brand = brands.get(i['brand'])
                product.specifications = i['specs']
                product.internal_price = i['price']
                product.internal_price_note = i['note']
                product.save()
            if prune:
                removed = self.prune(items)
            if dry_run:
                transaction.set_rollback(True)

        if not dry_run and not no_images:
            warnings += self.download_images(items)

        if options['list']:
            for i in items.values():
                self.stdout.write(f'{i["sku"]:40} {i["name"]}  [{i["brand"]}] {i["price"]} {i["note"]}')
        for w in warnings:
            self.stdout.write(self.style.WARNING(w))
        for name in removed:
            self.stdout.write(f'Removed (no longer in the list): {name}')
        mode = 'DRY RUN, nothing saved. ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            f'{mode}{len(items)} products: {created} created, {updated} updated, {len(removed)} removed'))

    def prune(self, items):
        """Deletes products this command made (known SKU prefixes) whose SKU is no longer in the list."""
        gone = Product.objects.filter(sku__regex=rf'^({"|".join(LIST_PREFIXES)})-').exclude(
            sku__in=[*items, *HIDDEN_SKUS])
        names = []
        for product in gone:
            names.append(product.name)
            files = [product.image.name] if product.image else []
            files += [extra.image.name for extra in product.gallery_images.all()]
            product.delete()
            for name in files:
                transaction.on_commit(lambda name=name: Product.image.field.storage.delete(name))
        return names

    def download_images(self, items):
        """Stores each product's list image. Skips hand-uploaded images and links already downloaded."""
        wanted = {}
        for product in Product.objects.filter(sku__in=items):
            link = items[product.sku]['image']
            hand_uploaded = product.image and not product.image_source
            if link and not hand_uploaded and image_source(link) != product.image_source:
                wanted.setdefault(link, []).append(product)
        self.stdout.write(f'Downloading {len(wanted)} images...')  # pasted pictures need no download
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = dict(zip(wanted, pool.map(fetch_image, wanted)))

        saved, warnings = 0, []
        for link, products in wanted.items():
            data, problem = results[link]
            for product in products:
                if data is None:
                    warnings.append(f'Image not downloaded for {product.name}: {problem}')
                    continue
                old = product.image.name if product.image else ''
                try:
                    product.image.save(f'{slugify(product.sku)[:60]}.jpg', ContentFile(web_picture(data)), save=False)
                except ValueError as error:  # not a readable picture
                    warnings.append(f'Image not usable for {product.name}: {error}')
                    continue
                product.image_source = image_source(link)
                product.save(update_fields=['image', 'image_source', 'updated_at'])
                if old and old != product.image.name:
                    product.image.storage.delete(old)
                saved += 1
        self.stdout.write(self.style.SUCCESS(f'{saved} images saved'))
        return warnings
