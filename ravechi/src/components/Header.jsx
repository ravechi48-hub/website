import React, { useState, useEffect, useRef } from 'react';
import { NavLink, Link, useLocation } from 'react-router-dom';
import { ArrowRight, Mail, MapPin, Phone } from 'lucide-react';

const NAV_LINKS = [
  { to: '/', label: 'Home', end: true },
  { to: '/products', label: 'Products' },
  { to: '/about', label: 'About Us' },
  { to: '/contact', label: 'Contact' },
];

// Keep in sync with the desktop breakpoint in index.css
const DESKTOP_QUERY = '(min-width: 860px)';

export default function Header() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const toggleRef = useRef(null);
  const location = useLocation();

  const closeMenu = () => setMenuOpen(false);

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 8);
    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  // Close the mobile menu on route change
  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  // While the mobile menu is open: lock scrolling, keep focus out of the page
  // behind it, and close on Escape or when resized up to the desktop layout.
  useEffect(() => {
    if (!menuOpen) return undefined;

    const page = document.querySelectorAll('main, .site-footer');
    const desktop = window.matchMedia(DESKTOP_QUERY);

    const handleKeyDown = (e) => {
      if (e.key !== 'Escape') return;
      setMenuOpen(false);
      toggleRef.current?.focus();
    };
    const handleResize = (e) => {
      if (e.matches) setMenuOpen(false);
    };

    document.body.style.overflow = 'hidden';
    page.forEach((el) => { el.inert = true; });
    window.addEventListener('keydown', handleKeyDown);
    desktop.addEventListener('change', handleResize);

    return () => {
      document.body.style.overflow = '';
      page.forEach((el) => { el.inert = false; });
      window.removeEventListener('keydown', handleKeyDown);
      desktop.removeEventListener('change', handleResize);
    };
  }, [menuOpen]);

  return (
    <>
      <a className="skip-link" href="#main">Skip to main content</a>

      <header
        className={`site-header ${scrolled ? 'scrolled' : ''} ${menuOpen ? 'menu-open' : ''}`}
        id="site-header"
      >
        <div className="container header-inner">
          <Link to="/" className="site-logo" aria-label="Ravechi Enterprises – Home" onClick={closeMenu}>
            <img className="site-logo__img" src="/logo.jpg" alt="" width="1024" height="896" />
            <span className="site-logo__text-wrap">
              <span className="site-logo__name">Ravechi Enterprises</span>
              <span className="site-logo__sub">Pvt. Ltd.</span>
            </span>
          </Link>

          <nav className="site-nav" aria-label="Primary">
            <ul className="site-nav__list" role="list">
              {NAV_LINKS.map(({ to, label, end }) => (
                <li key={to}>
                  <NavLink to={to} end={end} className="site-nav__link">
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <div className="header-actions">
            <a href="tel:+919879116687" className="header-phone">
              <Phone size={16} strokeWidth={2} aria-hidden="true" />
              <span>+91 98791 16687</span>
            </a>
            <Link to="/contact" className="header-cta">
              Get a Quote
              <ArrowRight size={16} strokeWidth={2.25} aria-hidden="true" />
            </Link>
            <button
              ref={toggleRef}
              className="nav-toggle"
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            >
              <span className="nav-toggle__line" aria-hidden="true" />
              <span className="nav-toggle__line" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <div
        id="mobile-menu"
        className={`mobile-menu ${menuOpen ? 'is-open' : ''}`}
        inert={!menuOpen}
      >
        <div className="container mobile-menu__inner">
          <nav aria-label="Mobile">
            <ul className="mobile-menu__list" role="list">
              {NAV_LINKS.map(({ to, label, end }) => (
                <li key={to}>
                  <NavLink to={to} end={end} className="mobile-menu__link" onClick={closeMenu}>
                    <span>{label}</span>
                    <ArrowRight size={20} strokeWidth={2} aria-hidden="true" />
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <div className="mobile-menu__footer">
            <Link to="/contact" className="header-cta" onClick={closeMenu}>
              Get a Quote
              <ArrowRight size={18} strokeWidth={2.25} aria-hidden="true" />
            </Link>
            <ul className="mobile-menu__contact" role="list">
              <li>
                <a href="tel:+919879116687">
                  <Phone size={17} aria-hidden="true" />
                  +91 98791 16687
                </a>
              </li>
              <li>
                <a href="mailto:ravechi53@gmail.com">
                  <Mail size={17} aria-hidden="true" />
                  ravechi53@gmail.com
                </a>
              </li>
              <li>
                <span>
                  <MapPin size={17} aria-hidden="true" />
                  Sayajigunj, Vadodara, Gujarat
                </span>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </>
  );
}
