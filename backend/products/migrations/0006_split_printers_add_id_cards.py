"""Split Toners & Printers into Printers and Toners & Cartridges, and add ID Cards."""
from django.db import migrations
from django.db.models import Q

PRINTERS = ('Printers', 'printers', '🖨️', 'Ink tank, laser, dot matrix and barcode printers.')
TONERS = ('Toners & Cartridges', 'toners-cartridges', '🖋️',
          'Toner cartridges, drum units and ink bottles for every major printer brand.')
ID_CARDS = ('ID Cards', 'id-cards', '🪪', 'ID card frames, blank PVC cards, holders, straps, hooks and yoyo reels.')
OLD = 'Toners & Printers'


def ensure(Category, name, slug, icon, description):
    cat, _ = Category.objects.get_or_create(name=name, defaults={'slug': slug, 'icon': icon, 'description': description})
    return cat


def forwards(apps, schema_editor):
    Category = apps.get_model('products', 'Category')
    Product = apps.get_model('products', 'Product')

    old = Category.objects.filter(name=OLD).first()
    if old and not Category.objects.filter(name=TONERS[0]).exists():
        # Keep the old row (and its id) as Toners & Cartridges
        old.name, old.slug, old.icon, old.description = TONERS
        old.save()
        toners = old
    else:
        toners = ensure(Category, *TONERS)
        if old:
            Product.objects.filter(category=old).update(category=toners)
            old.delete()

    printers = ensure(Category, *PRINTERS)
    is_printer = Q(sku__startswith='PRN-') | (
        Q(name__icontains='printer') & ~Q(name__icontains='cartridge') & ~Q(name__icontains='toner')
        & ~Q(name__icontains='ink for') & ~Q(name__icontains='drum'))
    Product.objects.filter(category=toners).filter(is_printer).update(category=printers)

    ensure(Category, *ID_CARDS)


class Migration(migrations.Migration):
    dependencies = [('products', '0005_product_image_source')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
