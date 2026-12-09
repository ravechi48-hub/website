from django.db import models
from django.utils.text import slugify

class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    icon = models.CharField(max_length=40, blank=True, help_text="Emoji or icon name (e.g. 💻, 🖨️, 📋)")
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    logo = models.ImageField(upload_to='brands/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def with_image(self):
        return self.filter(image__gt='')

    def visible(self):
        """What visitors see: only products with a picture, or all until the first one is added."""
        if Product.objects.with_image().exists():
            return self.with_image()
        return self


class Product(models.Model):
    objects = ProductQuerySet.as_manager()

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')
    sku = models.CharField(max_length=80, blank=True, help_text="Stock Keeping Unit / Product Code")
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Leave blank if quote on request")
    is_quote_only = models.BooleanField(default=True, help_text="Check to display 'Quote on Request'")
    # Staff only: never add these to ProductSerializer, the API is public
    internal_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="List price, visible to staff only")
    internal_price_note = models.CharField(max_length=160, blank=True, help_text="e.g. incl. GST")
    in_stock = models.BooleanField(default=True)
    specifications = models.TextField(blank=True, help_text="Technical specifications or bullet points")
    image = models.ImageField(upload_to='products/', blank=True, null=True, help_text="Primary product image")
    # Staff only: the price-list link the image was downloaded from. Blank means it was uploaded by hand.
    image_source = models.URLField(max_length=1000, blank=True, help_text="Price-list image link (set by the importer)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='products/gallery/')
    alt_text = models.CharField(max_length=160, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.product.name}"


class StoredFile(models.Model):
    """Image contents, written by products.storage.DatabaseStorage."""
    name = models.CharField(max_length=255, unique=True)
    data = models.BinaryField()
    content_type = models.CharField(max_length=40)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
