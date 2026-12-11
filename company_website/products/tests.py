import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from company_website.products.models import Product, ProductImage
from company_website.site_settings.models import SiteSettings


class ProductListRenderingTests(TestCase):
    def test_product_cards_use_existing_content_and_match_the_showcase_layout(self):
        Product.objects.create(
            name='Jigyasa',
            slug='jigyasa',
            short_description='AI agents for business workflows.',
            description='Product details',
            category='AI/ML Solution',
            features=['AI agents', 'Intelligent workflows'],
            status='published',
        )
        Product.objects.create(
            name='Draft product',
            slug='draft-product',
            short_description='Not public yet.',
            description='Draft details',
            status='draft',
        )

        response = self.client.get('/products/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Design the Concept of Your Business Idea Now')
        self.assertContains(response, 'WHY CHOOSE US')
        self.assertContains(response, 'class="product-showcase-card"')
        self.assertContains(response, 'class="product-showcase-card__art"')
        self.assertContains(response, 'AI/ML Solution')
        self.assertContains(response, 'Intelligent workflows')
        self.assertContains(response, 'aria-label="Contact us about Jigyasa"')
        self.assertContains(
            response,
            'class="product-showcase-card__action" href="/contact/"',
        )
        self.assertContains(response, 'Ready to Build the Future?')
        self.assertContains(response, 'Launch Your Project')
        self.assertNotContains(response, 'Draft product')

    def test_product_gallery_image_is_used_when_no_cover_is_set(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                product = Product.objects.create(
                    name='Gallery product',
                    slug='gallery-product',
                    short_description='Product summary.',
                    description='Product details',
                    status='published',
                )
                ProductImage.objects.create(
                    product=product,
                    image=SimpleUploadedFile('gallery.jpg', b'image-data', content_type='image/jpeg'),
                    alt_text='Product dashboard',
                )

                response = self.client.get('/products/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'alt="Product dashboard"')

    def test_product_cover_image_is_used_for_the_card_artwork(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                Product.objects.create(
                    name='Cover product',
                    slug='cover-product',
                    short_description='Product summary.',
                    description='Product details',
                    cover_image=SimpleUploadedFile('cover.jpg', b'image-data', content_type='image/jpeg'),
                    status='published',
                )

                response = self.client.get('/products/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'src="/media/products/cover.jpg"')

    def test_product_detail_uses_site_labels_and_reusable_cta_content(self):
        SiteSettings.objects.create(
            product_detail_features_heading='Highlights',
            product_cta_heading='Build with our team',
            product_cta_button_text='Talk to us',
            product_cta_button_url='/contact/?source=products',
        )
        product = Product.objects.create(
            name='Managed product',
            slug='managed-product',
            short_description='Product summary.',
            description='Product details',
            features=['Workflow automation'],
            status='published',
        )

        response = self.client.get(reverse('product_detail', args=[product.slug]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Highlights')
        self.assertContains(response, 'Build with our team')
        self.assertContains(response, 'Talk to us')
        self.assertContains(response, 'href="/contact/?source=products"')

    def test_product_cta_can_be_disabled_from_site_settings(self):
        SiteSettings.objects.create(product_cta_visible=False)
        Product.objects.create(
            name='Managed product',
            slug='managed-product',
            short_description='Product summary.',
            description='Product details',
            status='published',
        )

        listing = self.client.get('/products/')
        detail = self.client.get('/products/managed-product/')

        self.assertNotContains(listing, 'Ready to Build the Future?')
        self.assertNotContains(detail, 'Ready to Build the Future?')
