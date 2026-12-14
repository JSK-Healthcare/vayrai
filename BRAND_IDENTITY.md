# VAYRAI permanent brand identity

Official brand: **VAYRAI**
Official slogan: **AI-powered business growth**

The user-approved square artwork is the master brand image. Preserve its composition, typography, cyan orbital V, AI portrait, neural wave, dark background and original colours. Do not generate substitutes.

## Repository-owned assets

- `app/static/vayrai-brand.webp`: original, unchanged 1254 × 1254 WebP; SHA-256 `a5846820bb557c3bb0114c73270ed5d39b9ff30ace9640d69bb2e0b4a27a9611`.
- `app/static/vayrai-brand-mark.png`: compact 256 × 256 crop of the approved V emblem for small-scale navigation, favicon and inline transactional email. This derivative does not replace the master artwork.

Add both files before releasing the full visual identity. The template deliberately retains the previous mark and layout if the binary assets are missing, rather than serving broken images.

## Design tokens

| Token | Hex | Role |
|---|---|---|
| Deep midnight | #020D18 | Background |
| Navy | #04121F | Core dark background |
| Surface | #0A2234 | Panels |
| Electric cyan | #00DCE8 | Primary accents and actions |
| Cyan highlight | #6AF8FF | Highlights and icons |
| Ice white | #F5FBFF | Primary text |
| Muted blue-white | #B9D3E1 | Secondary text |

Use the shared stylesheet and brand lockup across public pages and private customer workspaces. Keep the approved master image uncropped on the homepage and separated from existing illustrations. Keep light assessment/report views legible, preserve third-party marks and semantic success/warning colours, and preserve accessible focus and reduced-motion behaviour.

Use the slogan consistently in metadata, header, footer and shared transactional email. Customer-specific creative material retains the customer's own identity.

## Release checks

1. Both assets exist in `app/static/`, and the master checksum matches.
2. Verify responsive homepage, shared navigation and footer, logo and favicon, social metadata, and inline email.
3. Verify existing assessment, portal, subscription and social flows; do not alter payment or data-access settings as part of a branding release.
4. Deploy only after asset and regression checks pass.
