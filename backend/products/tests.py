from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Brand, Category, Product, StoredFile

PRODUCTS = '/api/products/'


class SecurityTests(APITestCase):
    def setUp(self):
        cache.clear()  # rate-limit counters
        User = get_user_model()
        self.staff = User.objects.create_user('staff', password='test-Only-9x', is_staff=True)
        self.customer = User.objects.create_user('customer', password='test-Only-9x')
        self.category = Category.objects.create(name='Cat')
        self.brand = Brand.objects.create(name='Brand')
        self.product = Product.objects.create(
            name='Hidden', category=self.category, price=111, internal_price=222, is_quote_only=True, image='products/a.webp')
        self.public = Product.objects.create(
            name='Public', category=self.category, price=333, is_quote_only=False, image='products/b.webp')

    def sign_in(self, user):
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return token

    def assert_writes_denied(self, denied_status):
        for base, obj in (('products', self.product), ('categories', self.category), ('brands', self.brand)):
            url = f'/api/{base}/{obj.pk}/'
            for method in ('patch', 'put', 'delete'):
                response = getattr(self.client, method)(url, {'name': 'x'})
                self.assertEqual(response.status_code, denied_status, f'{method} {url}')
            self.assertEqual(self.client.post(f'/api/{base}/', {'name': 'x'}).status_code, denied_status)
        self.assertTrue(Product.objects.filter(name='Hidden').exists())

    def test_visitor_can_read_but_not_write(self):
        for base in ('products', 'categories', 'brands'):
            self.assertEqual(self.client.get(f'/api/{base}/').status_code, 200)
        self.assert_writes_denied(401)

    def test_non_staff_cannot_write(self):
        self.sign_in(self.customer)
        self.assert_writes_denied(403)

    def test_staff_can_write(self):
        self.sign_in(self.staff)
        r = self.client.post(PRODUCTS, {'name': 'New', 'category': self.category.pk})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.delete(f'{PRODUCTS}{r.data["id"]}/').status_code, 204)

    def test_hidden_prices_are_not_sent_to_visitors(self):
        data = {p['name']: p for p in self.client.get(PRODUCTS).json()['results']}
        self.assertIsNone(data['Hidden']['price'])
        self.assertEqual(data['Public']['price'], '333.00')
        self.assertNotIn('internal_price', data['Hidden'])
        self.assertNotContains(self.client.get(f'{PRODUCTS}{self.product.pk}/'), '222.00')

    def test_visitors_only_see_products_with_an_image(self):
        bare = Product.objects.create(name='No picture', category=self.category)
        names = {p['name'] for p in self.client.get(PRODUCTS).json()['results']}
        self.assertEqual(names, {'Hidden', 'Public'})
        self.assertEqual(self.client.get(f'{PRODUCTS}{bare.pk}/').status_code, 404)
        self.sign_in(self.staff)
        self.assertEqual(self.client.get(PRODUCTS).json()['count'], 3)

    def test_hidden_price_order_is_not_revealed(self):
        up = self.client.get(PRODUCTS, {'ordering': 'price'}).json()['results']
        down = self.client.get(PRODUCTS, {'ordering': '-price'}).json()['results']
        self.assertEqual([p['id'] for p in up], [p['id'] for p in down])

    def test_login_is_for_staff_only(self):
        ok = self.client.post('/api/auth/login/', {'username': 'staff', 'password': 'test-Only-9x'})
        self.assertEqual(ok.status_code, 200)
        self.assertIn('token', ok.data)
        wrong = self.client.post('/api/auth/login/', {'username': 'staff', 'password': 'nope'})
        customer = self.client.post('/api/auth/login/', {'username': 'customer', 'password': 'test-Only-9x'})
        self.assertEqual((wrong.status_code, customer.status_code), (400, 400))
        self.assertEqual(wrong.json(), customer.json())

    def test_login_is_rate_limited(self):
        codes = [self.client.post('/api/auth/login/', {'username': 'staff', 'password': 'no'}).status_code for _ in range(6)]
        self.assertEqual(codes, [400] * 5 + [429])

    def test_expired_token_is_refused(self):
        token = self.sign_in(self.staff)
        Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(hours=13))
        self.assertEqual(self.client.delete(f'{PRODUCTS}{self.product.pk}/').status_code, 401)

    def test_logout_cancels_token(self):
        self.sign_in(self.staff)
        self.assertEqual(self.client.post('/api/auth/logout/').status_code, 204)
        self.assertEqual(self.client.post(PRODUCTS, {'name': 'x', 'category': self.category.pk}).status_code, 401)

    def test_bad_gallery_file_is_refused_without_saving_product(self):
        self.sign_in(self.staff)
        before = Product.objects.count()
        fake = SimpleUploadedFile('page.html', b'<script>alert(1)</script>', content_type='image/png')
        r = self.client.post(PRODUCTS, {'name': 'x', 'category': self.category.pk, 'gallery_files': [fake]}, format='multipart')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Product.objects.count(), before)

    def test_oversized_image_is_refused(self):
        self.sign_in(self.staff)
        buffer = BytesIO()
        Image.new('RGB', (2, 2)).save(buffer, 'PNG')
        big = SimpleUploadedFile('big.png', buffer.getvalue() + b'\0' * (11 * 1024 * 1024), content_type='image/png')
        r = self.client.post(PRODUCTS, {'name': 'x', 'category': self.category.pk, 'image': big}, format='multipart')
        self.assertEqual(r.status_code, 400)
        self.assertIn('10 MB', str(r.data))

    def test_all_products_show_until_the_first_image_is_added(self):
        Product.objects.update(image='')
        self.assertEqual(self.client.get(PRODUCTS).json()['count'], 2)

    def test_uploaded_image_is_kept_in_the_database_and_served(self):
        self.sign_in(self.staff)
        buffer = BytesIO()
        Image.new('RGB', (2000, 1000), 'red').save(buffer, 'WEBP')
        upload = SimpleUploadedFile('x.webp', buffer.getvalue(), content_type='image/webp')
        r = self.client.patch(f'{PRODUCTS}{self.product.pk}/', {'image': upload}, format='multipart')
        self.assertEqual(r.status_code, 200)
        stored = StoredFile.objects.get()
        self.client.credentials()
        served = self.client.get(r.json()['image'])
        self.assertEqual((served.status_code, served['Content-Type']), (200, 'image/webp'))
        self.assertEqual(served.content, bytes(stored.data))
        self.assertEqual(max(Image.open(BytesIO(served.content)).size), 1200)
        again = self.client.get(r.json()['image'], HTTP_IF_NONE_MATCH=served['ETag'])
        self.assertEqual(again.status_code, 304)

    def test_svg_is_refused(self):
        self.sign_in(self.staff)
        svg = SimpleUploadedFile('x.svg', b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>', content_type='image/svg+xml')
        self.assertEqual(self.client.patch(f'{PRODUCTS}{self.product.pk}/', {'image': svg}, format='multipart').status_code, 400)


class PriceListImportTests(APITestCase):
    def test_colours_become_one_product(self):
        from .management.commands.import_price_list import inks
        rows = [('Brand', 'Model', 'BK', 'CYAN') + (None,) * 6,
                ('Epson', '003', 296.61, 406.78, None, None, None, None, 'https://example.com/a.jpg', None)]
        [only] = list(inks(rows))
        self.assertEqual(only['name'], 'Compatible Ink for Epson 003')
        self.assertIn('Colours: Black, Cyan', only['specs'])
        self.assertEqual(str(only['price']), '296.61')

    def test_prune_keeps_products_added_by_hand(self):
        from .management.commands.import_price_list import Command
        category = Category.objects.get_or_create(name='Inks')[0]
        for code in ('INK-EPSON-003-BK', 'INK-EPSON-003', 'CAM-ACR-12'):
            Product.objects.create(sku=code, name=code, category=category)
        removed = Command().prune({'INK-EPSON-003': {}})
        self.assertEqual(removed, ['INK-EPSON-003-BK'])
        self.assertEqual(set(Product.objects.values_list('sku', flat=True)), {'INK-EPSON-003', 'CAM-ACR-12'})

    def test_brands_can_be_counted_within_a_category(self):
        inks = Category.objects.get_or_create(name='Inks')[0]
        printers = Category.objects.get_or_create(name='Printers')[0]
        canon = Brand.objects.create(name='Canon')
        Product.objects.create(sku='INK-CANON-790', name='Ink', category=inks, brand=canon)
        Product.objects.create(sku='PRN-CANON-G2010', name='Printer', category=printers, brand=canon)
        counts = {b['slug']: b['products_count'] for b in self.client.get(f'/api/brands/?category={inks.slug}').json()}
        self.assertEqual(counts['canon'], 1)
        counts = {b['slug']: b['products_count'] for b in self.client.get('/api/brands/').json()}
        self.assertEqual(counts['canon'], 2)
