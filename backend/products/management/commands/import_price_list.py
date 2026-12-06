"""
Import the Ravechi marketing price list (.xlsx) into the product catalogue.

    python manage.py import_price_list "MARKETING LIST.xlsx" --dry-run
    python manage.py import_price_list "MARKETING LIST.xlsx"

Safe to re-run: products are matched by SKU, so a newer list updates them in
place. Images, descriptions, public prices and stock status set in the admin
are kept, and nothing is ever deleted.

List prices go into Product.internal_price, which the public API never returns.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from openpyxl import load_workbook

from products.models import Brand, Category, Product

STATIONERY = 'Office Stationery & Books'
LABELS = 'Barcode Labels & Thermal Rolls'
PRINTING = 'Toners & Printers'
COMPUTERS = 'Computers & Peripherals'

INCL_GST = 'incl. GST'
GST_UNKNOWN = 'GST not stated in list'

MAKER_NAMES = {
    'hp': 'HP', 'canon': 'Canon', 'epson': 'Epson', 'brother': 'Brother',
    'ricoh': 'Ricoh', 'samsung': 'Samsung', 'pantam': 'Pantum',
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


def item(code, name, category, price, note, brand='', specs=()):
    return {
        'sku': code, 'name': name, 'category': category, 'brand': brand, 'price': price, 'note': note,
        'specs': '\n'.join(f'{k}: {v}' for k, v in specs if v),
    }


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
            yield item(sku('LAM', label), f'Laminator Machine {label}', STATIONERY, money(row[2]), GST_UNKNOWN)
            continue
        for variant, cell in list(zip(variants, row))[2:]:
            if variant and money(cell):
                grade, colour = variant.split()
                yield item(
                    sku('LP', label, variant), f'Lamination Pouch {label} – {grade} {colour.title()}',
                    STATIONERY, money(cell), GST_UNKNOWN, specs=[('Size', label), ('Type', variant)],
                )


def printers(rows):
    for row in rows[1:]:
        brand, model, kind = maker(row[0]), text(row[1]), text(row[2])
        if not brand or not model:
            continue
        full = model if model.startswith(brand) else f'{brand} {model}'
        label = PRINTER_TYPES.get(kind, f'{kind.title()} Printer')
        yield item(sku('PRN', full), f'{full} {label}', PRINTING, money(row[3]), INCL_GST,
                   brand, [('Model', model), ('Type', label)])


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
        yield item(sku('PP', size or 'card', detail, pack), f'{pretty} ({pack})', STATIONERY, money(row[3]),
                   GST_UNKNOWN, specs=[('Size', size), ('Type', detail), ('Pack', pack)])


def cartridges(rows):
    brand = ''
    for row in rows:
        model, price = text(row[0]), money(row[1])
        if not model or model == 'MODEL':
            continue
        if price is None and not text(row[1]):
            brand = maker(model)
            continue
        kind = 'Drum Unit' if model.startswith('DR') else 'Cartridge'
        yield item(sku('CTG', brand, model), f'Compatible {kind} for {brand} {model}', PRINTING, price, GST_UNKNOWN,
                   specs=[('Compatible with', f'{brand} {model}'), ('Note', 'Compatible product, not an original manufacturer part')])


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
        for colour, cell in list(zip(colours, row))[2:]:
            if colour and money(cell):
                shade = COLOURS.get(colour.upper(), colour.title())
                yield item(
                    sku('INK', brand, model, colour), f'Compatible Ink for {brand} {model} – {shade}',
                    PRINTING, money(cell), GST_UNKNOWN,
                    specs=[('Compatible with', f'{brand} {model}'), ('Colour', shade),
                           ('Note', 'Compatible product, not an original manufacturer part')])


def keyboards(rows):
    for row in rows[1:]:
        brand, model, product = maker(row[1]), text(row[2]), text(row[3])
        if brand and model:
            yield item(sku('KBM', brand, model, product), f'{brand} {model} {product}', COMPUTERS, money(row[6]),
                       INCL_GST, brand, [('Model', model), ('Type', text(row[4])), ('Connectivity', text(row[5]))])


def labels(rows):
    for row in rows[1:]:
        model, kind = text(row[1]), text(row[3])
        if not model:
            continue
        size, _, rest = model.lower().partition('mm')
        qty, _, ups = rest.lstrip('x').partition(' ')
        name = f'Barcode Label {size} mm – {qty} pcs, {kind}' + (f' ({ups.upper()})' if ups else '')
        yield item(sku('BCL', model, kind), name, LABELS, money(row[2]), GST_UNKNOWN,
                   specs=[('Size', f'{size} mm'), ('Quantity', qty), ('Across', ups.upper()), ('Material', kind)])


SHEETS = {
    'Lamination Pouch': lamination, 'Printer': printers, 'PhotoPaper Glossy': photo_paper,
    'Cartridge': cartridges, 'Keyboard': keyboards, 'INK': inks, 'Barcode label': labels,
}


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
        rows = [tuple(r) + (None,) * 9 for r in book[tabs[tab]].iter_rows(values_only=True)]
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

    def handle(self, *args, path, dry_run, **options):
        try:
            items, warnings = read_price_list(path)
        except FileNotFoundError:
            raise CommandError(f'File not found: {path}')

        created = updated = 0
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
            if dry_run:
                transaction.set_rollback(True)

        if options['list']:
            for i in items.values():
                self.stdout.write(f'{i["sku"]:40} {i["name"]}  [{i["brand"]}] {i["price"]} {i["note"]}')
        for w in warnings:
            self.stdout.write(self.style.WARNING(w))
        mode = 'DRY RUN, nothing saved. ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(f'{mode}{len(items)} products: {created} created, {updated} updated'))
