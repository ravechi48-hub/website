"""Give Lamination Pouches, Photo Papers and Inks their own categories, and add Office Printing Solutions."""
from django.db import migrations

LAMINATION = ('Lamination Pouches', 'lamination-pouches', '📄',
              'Lamination pouches in every size and thickness, and laminator machines.')
PHOTO_PAPER = ('Photo Papers', 'photo-papers', '🖼️', 'Glossy and matte photo papers, sticker sheets and PVC sheets.')
INKS = ('Inks', 'inks', '💧', 'Ink bottles for Canon, Epson, Brother and HP ink tank printers.')
PRINTING = ('Office Printing Solutions', 'office-printing-solutions', '🗂️',
            'Letterheads, visiting cards, bill books, brochures, calendars and customised corporate gifts.')
TONERS_DESCRIPTION = 'Toner cartridges and drum units for every major printer brand.'


def ensure(Category, name, slug, icon, description):
    cat, _ = Category.objects.get_or_create(name=name, defaults={'slug': slug, 'icon': icon, 'description': description})
    return cat


def forwards(apps, schema_editor):
    Category = apps.get_model('products', 'Category')
    Product = apps.get_model('products', 'Product')

    lamination = ensure(Category, *LAMINATION)
    Product.objects.filter(sku__regex=r'^(LP|LAM)-').update(category=lamination)
    photo = ensure(Category, *PHOTO_PAPER)
    Product.objects.filter(sku__startswith='PP-').update(category=photo)
    inks = ensure(Category, *INKS)
    Product.objects.filter(sku__startswith='INK-').update(category=inks)
    ensure(Category, *PRINTING)
    Category.objects.filter(slug='toners-cartridges').update(description=TONERS_DESCRIPTION)


class Migration(migrations.Migration):
    dependencies = [('products', '0006_split_printers_add_id_cards')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
