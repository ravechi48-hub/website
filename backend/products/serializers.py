from rest_framework import serializers
from .storage import TYPES
from .models import Category, Brand, Product, ProductImage

MAX_IMAGE_MB = 10
MAX_GALLERY_IMAGES = 10


def check_image_size(image):
    if image and (getattr(image, 'content_type', '') or '').split(';')[0] not in TYPES.values():
        raise serializers.ValidationError('Use a JPG, PNG or WEBP image.')
    if image and image.size > MAX_IMAGE_MB * 1024 * 1024:
        raise serializers.ValidationError(f'Images must be {MAX_IMAGE_MB} MB or smaller.')


class GalleryUploadSerializer(serializers.Serializer):
    gallery_files = serializers.ListField(
        child=serializers.ImageField(validators=[check_image_size]),
        required=False, max_length=MAX_GALLERY_IMAGES,
    )

class VisibleCountMixin:
    def get_products_count(self, obj):
        products = obj.products.visible()
        category = self.context.get('category')
        if category:  # brands counted within one category
            products = products.filter(category__slug=category)
        return products.count()


class CategorySerializer(VisibleCountMixin, serializers.ModelSerializer):
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'icon', 'description', 'products_count']


class BrandSerializer(VisibleCountMixin, serializers.ModelSerializer):
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = Brand
        fields = ['id', 'name', 'slug', 'logo', 'products_count']


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'uploaded_at']


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    brand_name = serializers.CharField(source='brand.name', read_only=True)
    brand_slug = serializers.CharField(source='brand.slug', read_only=True)
    gallery_images = ProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            'id',
            'name',
            'slug',
            'category',
            'category_name',
            'category_slug',
            'brand',
            'brand_name',
            'brand_slug',
            'sku',
            'description',
            'price',
            'is_quote_only',
            'in_stock',
            'specifications',
            'image',
            'gallery_images',
            'created_at',
            'updated_at'
        ]
        extra_kwargs = {
            'category': {'required': True},
            'image': {'required': False, 'validators': [check_image_size]}
        }

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        is_staff = bool(request and request.user and request.user.is_staff)
        # "Quote on Request" must hide the price itself, not just its label
        if instance.is_quote_only and not is_staff:
            data['price'] = None
        return data
