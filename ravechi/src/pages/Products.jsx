import React, { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';

import { API_BASE, mediaUrl } from '../api';

// The colours or thicknesses a product comes in, from its specifications
const optionsLine = (p) =>
  (p.specifications || '').split('\n').find((line) => /^(Colours|Available in):/.test(line));

export default function Products() {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [loading, setLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [nextUrl, setNextUrl] = useState(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedBrand, setSelectedBrand] = useState('');

  useEffect(() => {
    // No empty filters: a category is listed once it has a visible product
    fetch(`${API_BASE}/categories/`)
      .then((r) => (r.ok ? r.json() : []))
      .then((catData) => setCategories((catData || []).filter((c) => c.products_count > 0)))
      .catch((err) => console.error('Failed to load categories:', err));
  }, []);

  useEffect(() => {
    // Only the brands that have products in the chosen category
    const controller = new AbortController();
    const query = selectedCategory ? `?category=${encodeURIComponent(selectedCategory)}` : '';
    fetch(`${API_BASE}/brands/${query}`, { signal: controller.signal })
      .then((r) => (r.ok ? r.json() : []))
      .then((brandData) => {
        const shown = (brandData || []).filter((b) => b.products_count > 0);
        setBrands(shown);
        // A brand picked earlier that has nothing in this category would show an empty page
        setSelectedBrand((current) => (shown.some((b) => b.slug === current) ? current : ''));
      })
      .catch((err) => {
        if (err.name !== 'AbortError') console.error('Failed to load brands:', err);
      });
    return () => controller.abort();
  }, [selectedCategory]);

  useEffect(() => {
    // Cancelled when filters change, so a slow old response can't replace a newer one
    const controller = new AbortController();
    setLoading(true);
    setLoadingMore(false);
    setNextUrl(null);
    let url = `${API_BASE}/products/?search=${encodeURIComponent(search)}`;
    if (selectedCategory) url += `&category=${encodeURIComponent(selectedCategory)}`;
    if (selectedBrand) url += `&brand=${encodeURIComponent(selectedBrand)}`;

    const timer = setTimeout(() => {
      fetch(url, { signal: controller.signal })
        .then((res) => (res.ok ? res.json() : { results: [] }))
        .then((data) => {
          setProducts(data.results || []);
          setTotal(data.count || 0);
          setNextUrl(data.next || null);
          setLoading(false);
        })
        .catch((err) => {
          if (err.name === 'AbortError') return;
          console.error('Failed to fetch products:', err);
          setLoading(false);
        });
    }, 200);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [search, selectedCategory, selectedBrand]);

  const queryKey = `${search}|${selectedCategory}|${selectedBrand}`;
  const queryRef = useRef(queryKey);
  queryRef.current = queryKey;

  const loadMore = () => {
    const key = queryKey;
    setLoadingMore(true);
    fetch(nextUrl)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((data) => {
        if (queryRef.current !== key) return;
        setProducts((prev) => [...prev, ...data.results]);
        setNextUrl(data.next);
      })
      .catch((err) => console.error('Failed to load more products:', err))
      .finally(() => {
        if (queryRef.current === key) setLoadingMore(false);
      });
  };

  return (
    <main id="main">
      {/* PAGE HERO */}
      <section className="page-hero" aria-labelledby="products-hero-title">
        <div className="container">
          <span className="page-eyebrow">Product Catalogue</span>
          <h1 className="page-hero__title" id="products-hero-title">
            Our Products &amp; Supplies
          </h1>
          <p className="page-hero__sub">
            Browse our wide selection of computers, office stationery, toners, printing solutions &amp; housekeeping supplies.
          </p>
        </div>
      </section>

      {/* FILTER & SEARCH SECTION */}
      <section className="section" style={{ paddingBlock: '3rem 5rem' }}>
        <div className="container">
          {/* Search bar */}
          <div style={{ maxWidth: '36rem', margin: '0 auto 2rem' }}>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search products by title, SKU, or keyword…"
              style={{
                width: '100%',
                padding: '0.85rem 1.4rem',
                fontSize: '1rem',
                borderRadius: '999px',
                border: '1.5px solid var(--clr-border)',
                outline: 'none',
                background: '#fff',
                boxShadow: '0 4px 16px rgba(10,36,99,0.06)'
              }}
            />
          </div>

          {/* Category Filter Chips */}
          <div style={{ textAlign: 'center', marginBottom: '0.75rem' }}>
            <span style={{ fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--clr-text-muted)', letterSpacing: '0.08em' }}>
              Filter by Category
            </span>
          </div>
          <div className="product-filters" style={{ justifyContent: 'center' }}>
            <button
              type="button"
              className={`filter-chip ${selectedCategory === '' ? 'active' : ''}`}
              onClick={() => setSelectedCategory('')}
            >
              All Categories
            </button>
            {categories.map((cat) => (
              <button
                key={cat.id}
                type="button"
                className={`filter-chip ${selectedCategory === cat.slug ? 'active' : ''}`}
                onClick={() => setSelectedCategory(selectedCategory === cat.slug ? '' : cat.slug)}
              >
                {cat.icon && `${cat.icon} `}
                {cat.name}
              </button>
            ))}
          </div>

          {/* Brand Filter Chips */}
          {brands.length > 0 && (
            <>
              <div style={{ textAlign: 'center', margin: '1.25rem 0 0.5rem' }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--clr-text-muted)', letterSpacing: '0.08em' }}>
                  Filter by Brand
                </span>
              </div>
              <div className="product-filters" style={{ justifyContent: 'center' }}>
                <button
                  type="button"
                  className={`filter-chip ${selectedBrand === '' ? 'active' : ''}`}
                  onClick={() => setSelectedBrand('')}
                >
                  All Brands
                </button>
                {brands.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    className={`filter-chip ${selectedBrand === b.slug ? 'active' : ''}`}
                    onClick={() => setSelectedBrand(selectedBrand === b.slug ? '' : b.slug)}
                  >
                    {b.name}
                  </button>
                ))}
              </div>
            </>
          )}

          {/* Product Grid */}
          {loading ? (
            <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'var(--clr-text-muted)' }}>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>⏳</div>
              <p>Loading products…</p>
            </div>
          ) : products.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '4rem 1rem', background: 'var(--clr-surface)', borderRadius: 'var(--radius-lg)' }}>
              <div style={{ fontSize: '3rem', marginBottom: '0.5rem' }}>📦</div>
              <h3 style={{ color: 'var(--clr-brand)', marginBottom: '0.5rem' }}>No products found</h3>
              <p style={{ color: 'var(--clr-text-muted)', marginBottom: '1.5rem' }}>
                Try adjusting your search terms or filters, or ask us for a quote.
              </p>
              <Link to="/contact" className="btn btn--primary">
                Contact us →
              </Link>
            </div>
          ) : (
            <div className="products-grid">
              {products.map((p) => (
                <div key={p.id} className="product-card">
                  <div className="product-card__image-wrap">
                    {p.image ? (
                      <img
                        src={mediaUrl(p.image)}
                        alt={p.name}
                        className="product-card__image"
                        loading="lazy"
                      />
                    ) : (
                      <span className="product-card__placeholder">
                        {p.category_name?.includes('Computer')
                          ? '💻'
                          : p.category_name?.includes('Printer')
                          ? '🖨️'
                          : p.category_name?.includes('Stationery')
                          ? '📋'
                          : p.category_name?.includes('Barcode')
                          ? '🏷️'
                          : p.category_name?.includes('ID Card')
                          ? '🪪'
                          : p.category_name?.includes('Toner')
                          ? '🖋️'
                          : p.category_name?.includes('Ink')
                          ? '💧'
                          : p.category_name?.includes('Lamination')
                          ? '📄'
                          : p.category_name?.includes('Photo')
                          ? '🖼️'
                          : p.category_name?.includes('Printing Solutions')
                          ? '🗂️'
                          : '📦'}
                      </span>
                    )}

                    {p.brand_name && (
                      <span className="product-card__badge-brand">
                        {p.brand_name}
                      </span>
                    )}
                  </div>

                  <div className="product-card__body">
                    <span className="product-card__category">{p.category_name}</span>
                    <h3 className="product-card__title">{p.name}</h3>
                    {p.sku && <span className="product-card__sku">SKU: {p.sku}</span>}
                    {optionsLine(p) && <p className="product-card__options">{optionsLine(p)}</p>}
                    {p.description && <p className="product-card__desc">{p.description}</p>}

                    <div className="product-card__footer">
                      <div>
                        {p.is_quote_only || !p.price ? (
                          <span className="product-card__quote-tag">Quote on Request</span>
                        ) : (
                          <span className="product-card__price">₹{Number(p.price).toLocaleString('en-IN')}</span>
                        )}
                      </div>

                      <Link
                        to={`/contact?subject=quote&product=${encodeURIComponent(p.name)}`}
                        className="btn btn--outline"
                        style={{ padding: '0.4rem 0.9rem', fontSize: '0.8rem' }}
                      >
                        Enquire →
                      </Link>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {!loading && products.length > 0 && (
            <div style={{ textAlign: 'center', marginTop: '2.5rem' }}>
              <p style={{ color: 'var(--clr-text-muted)', fontSize: '.9rem', marginBottom: '1rem' }} aria-live="polite">
                Showing {products.length} of {total} products
              </p>
              {nextUrl && (
                <button type="button" className="btn btn--blue" onClick={loadMore} disabled={loadingMore}>
                  {loadingMore ? 'Loading…' : 'Load more products'}
                </button>
              )}
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
