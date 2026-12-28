import React, { useState } from 'react';

import { mediaUrl } from '../api';

// A product's photo. When it has extra photos (other colours or thicknesses),
// small thumbnails under it switch between them.
export default function ProductPhotos({ product, children }) {
  const extras = (product.gallery_images || []).filter((g) => g.image);
  const photos = [
    ...(product.image ? [{ id: 'main', src: product.image, label: product.name }] : []),
    ...extras.map((g) => ({ id: g.id, src: g.image, label: g.alt_text || product.name })),
  ];
  const [chosen, setChosen] = useState(0);
  const photo = photos[chosen] || photos[0];

  return (
    <>
      <div className="product-card__image-wrap">
        {photo && (
          <img src={mediaUrl(photo.src)} alt={photo.label} className="product-card__image" loading="lazy" />
        )}
        {children}
      </div>
      {photos.length > 1 && (
        <div className="product-card__thumbs" role="group" aria-label={`Photos of ${product.name}`}>
          {photos.map((p, i) => (
            <button
              key={p.id}
              type="button"
              className={`product-card__thumb ${i === chosen ? 'active' : ''}`}
              aria-label={`Show photo ${i + 1} of ${photos.length}: ${p.label}`}
              aria-pressed={i === chosen}
              onClick={() => setChosen(i)}
            >
              <img src={mediaUrl(p.src)} alt="" loading="lazy" />
            </button>
          ))}
        </div>
      )}
    </>
  );
}
