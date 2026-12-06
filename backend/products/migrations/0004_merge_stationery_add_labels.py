"""Merge the two stationery categories and add Barcode Labels & Thermal Rolls."""
from django.db import migrations
from django.db.models import Q

MERGED = ('Office Stationery & Books', 'office-stationery-books', '📋',
          'Files, folders, pens, paper, registers, notebooks, school books and art kits.')
LABELS = ('Barcode Labels & Thermal Rolls', 'barcode-labels-thermal-rolls', '🏷️',
          'Barcode labels in every size and thermal paper rolls for billing machines.')
OLD = ['Office Stationery', 'Officeware & Stationery', 'Books & Stationery']


def get_or_make(Category, name, slug, icon, description):
    cat = Category.objects.filter(name=name).first()
    if cat is None:
        cat = Category.objects.create(name=name, slug=slug, icon=icon, description=description)
    return cat


def forwards(apps, schema_editor):
    Category = apps.get_model('products', 'Category')
    Product = apps.get_model('products', 'Product')

    old = list(Category.objects.filter(name__in=OLD))
    if old or not Category.objects.filter(name=MERGED[0]).exists():
        merged = Category.objects.filter(name=MERGED[0]).first()
        if merged is None and old:
            # Keep the first old row (and its id) so nothing else that points at it breaks
            merged = old.pop(0)
            merged.name, merged.slug, merged.icon, merged.description = MERGED
            merged.save()
        elif merged is None:
            merged = get_or_make(Category, *MERGED)
        for cat in old:
            Product.objects.filter(category=cat).update(category=merged)
            cat.delete()

    labels = get_or_make(Category, *LABELS)
    Product.objects.filter(
        Q(sku__startswith='BCL') | Q(name__istartswith='Barcode Label') | Q(name__icontains='thermal roll')
    ).update(category=labels)


class Migration(migrations.Migration):
    dependencies = [('products', '0003_stored_file')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
