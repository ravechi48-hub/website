import React from 'react';
import { useSearchParams } from 'react-router-dom';
import WhatsAppButton from '../components/WhatsAppButton';

export default function Contact() {
  // Set by the Enquire buttons on the Products page
  const [params] = useSearchParams();
  const product = (params.get('product') || '').slice(0, 200);
  const message = product
    ? `Hello Ravechi Enterprises, I would like a quote for: ${product}`
    : 'Hello Ravechi Enterprises, I have an enquiry.';

  return (
    <main id="main">
      {/* PAGE HERO */}
      <section className="page-hero" aria-labelledby="contact-hero-title">
        <div className="container">
          <span className="page-eyebrow">Get in Touch</span>
          <h1 className="page-hero__title" id="contact-hero-title">Contact Ravechi Enterprises</h1>
          <p className="page-hero__sub">We're here to help. Reach out for quotes, bulk orders, or any supply enquiry.</p>
        </div>
      </section>

      {/* CONTACT SECTION */}
      <section className="section" aria-labelledby="contact-title">
        <div className="container">
          <div className="contact-grid">
            {/* Contact Info */}
            <div>
              <h2 className="section-title" id="contact-title" style={{ textAlign: 'left', marginBlockEnd: '1.5rem' }}>
                Get in Touch
              </h2>

              <div className="contact-info__item">
                <div className="contact-info__icon" aria-hidden="true">📍</div>
                <div>
                  <div className="contact-info__label">Our Address</div>
                  <div className="contact-info__value">
                    GF - 14/15, Silver Line Complex,
                    <br />
                    Opp. BBC Tower Sayajigunj, Sarod, Sayajiganj,
                    <br />
                    Vadodara, Gujarat 390007
                  </div>
                </div>
              </div>

              <div className="contact-info__item">
                <div className="contact-info__icon" aria-hidden="true">📞</div>
                <div>
                  <div className="contact-info__label">Phone Numbers</div>
                  <div className="contact-info__value">
                    <a href="tel:+919879116687">+91 98791 16687</a>
                    <br />
                    <a href="tel:+919925882250">+91 99258 82250</a>
                    <br />
                    <a href="tel:+919925882255">+91 99258 82255</a>
                  </div>
                </div>
              </div>

              <div className="contact-info__item">
                <div className="contact-info__icon" aria-hidden="true">✉️</div>
                <div>
                  <div className="contact-info__label">Email Address</div>
                  <div className="contact-info__value">
                    <a href="mailto:ravechi53@gmail.com">ravechi53@gmail.com</a>
                  </div>
                </div>
              </div>

              <div className="contact-info__item">
                <div className="contact-info__icon" aria-hidden="true">🕐</div>
                <div>
                  <div className="contact-info__label">Business Hours</div>
                  <div className="contact-info__value">
                    Monday – Saturday: 10:00 AM – 7:00 PM
                    <br />
                    Sunday: Closed
                  </div>
                </div>
              </div>

              {/* Map embed */}
              <div className="map-wrap" aria-label="Map showing Ravechi Enterprises location in Sayajigunj, Vadodara">
                <iframe
                  src="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3691.1!2d73.185!3d22.308!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x395fcf0000000001%3A0x1!2sSayajigunj%2C+Vadodara%2C+Gujarat!5e0!3m2!1sen!2sin!4v1700000000000"
                  allowFullScreen
                  loading="lazy"
                  referrerPolicy="no-referrer-when-downgrade"
                  title="Ravechi Enterprises location map"
                ></iframe>
              </div>
            </div>

            <div className="form-card whatsapp-card">
              <h2 className="form-title">Chat with us on WhatsApp</h2>
              {product ? (
                <p>
                  You are asking about <strong>{product}</strong>. Your message will be ready to send, so just add the
                  quantity you need.
                </p>
              ) : (
                <p>Send us your requirement, a product list or a photo, and we will reply with a quote.</p>
              )}
              <WhatsAppButton message={message}>
                {product ? 'Enquire on WhatsApp' : 'Chat on WhatsApp'}
              </WhatsAppButton>
              <p className="whatsapp-card__note">Monday – Saturday, 10:00 AM – 7:00 PM</p>
            </div>
          </div>
        </div>
      </section>

      {/* QUICK CALL CTA */}
      <section className="section section--alt">
        <div className="container">
          <div className="cta-banner">
            <div>
              <h2 className="cta-banner__title">Prefer to call directly?</h2>
              <p className="cta-banner__sub">Our team is available Monday–Saturday, 10 AM to 7 PM.</p>
            </div>
            <div className="cta-banner__actions">
              <a href="tel:+919879116687" className="btn btn--glass">📞 +91 98791 16687</a>
              <a href="tel:+919925882250" className="btn btn--primary">+91 99258 82250</a>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
