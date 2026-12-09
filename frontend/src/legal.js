// One place for the details the legal pages and footers share.
// Change LEGAL_VERSION whenever the Terms or Privacy Policy text changes in a way people should agree to again,
// and keep it equal to CURRENT_TERMS_VERSION in app/routers/auth.py.
export const LEGAL_VERSION = "2026-12-10";
export const LEGAL_UPDATED = "10 December 2026";
export const OPERATOR = "SyntaxSavvy Technologies";
export const PRODUCT = "FarmLink Zambia";
// Set VITE_CONTACT_EMAIL where the website is built (Vercel) so people know where to write. Hidden until set.
export const CONTACT_EMAIL = (import.meta.env?.VITE_CONTACT_EMAIL || "").trim();
export const copyright = () => `© ${new Date().getFullYear()} ${OPERATOR}. ${PRODUCT}. All rights reserved.`;
