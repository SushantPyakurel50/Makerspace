# Confidential Trading — Next.js website

A modern, responsive corporate website frontend for Confidential Trading Pvt. Ltd.

## Run locally

Requirements: Node.js 20.9 or newer.

```bash
cd website
npm install
npm run dev
```

Open http://localhost:3000.

## Production build

```bash
npm run build
npm run start
```

## Stack

- Next.js App Router + React + TypeScript
- Tailwind CSS v4 (base import) with a custom responsive design system
- Framer Motion for restrained reveal and product-grid transitions
- Lucide icons

## Notes

- The original Django + Oracle Makerspace application remains unchanged at the repository root.
- This frontend is an independent `website/` app and uses the public company details and product/brand information visible on confidential.com.np.
- Product and hero photography currently uses remote Unsplash image URLs as visual placeholders. Replace these with approved company/product photography before production.
- The contact actions use the published company email and phone details. No form backend or CMS is wired yet.
- Product filters run client-side against the featured catalogue; connect the Django API or a CMS for live catalogue management.
