"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowDown, ArrowRight, ArrowUpRight, Check, ChevronDown, Globe2,
  Instagram, Linkedin, Mail, MapPin, Menu, PackageCheck, Phone,
  ShieldCheck, Truck, X,
} from "lucide-react";

const brands = [
  { name: "3Sisters", type: "Beverages", note: "Refreshing choices, made to share." },
  { name: "NAWON", type: "Beverages", note: "A world of flavour in every sip." },
  { name: "SuperChef", type: "HORECA", note: "Dependable essentials for every kitchen." },
  { name: "Rothe", type: "Chocolate & confectionery", note: "A little moment of indulgence." },
];

const products = [
  { name: "Falooda Drink · Almond", brand: "NAWON", category: "Beverages", size: "290 ml", image: "photo-1544145945-f90425340c7e" },
  { name: "Boba Queen · Mini Taro", brand: "NAWON", category: "Beverages", size: "Bubble tea", image: "photo-1556679343-c7306c1976bc" },
  { name: "Cranberry Malt Beverage", brand: "3Sisters", category: "Beverages", size: "250 ml", image: "photo-1513558161293-cacf9ea942c8" },
  { name: "Ginger Malt Beverage", brand: "3Sisters", category: "Beverages", size: "Refreshing malt", image: "photo-1600271886742-f049cd451bba" },
  { name: "Baked Beans", brand: "SuperChef", category: "HORECA", size: "400 g", image: "photo-1547592180-85f173990554" },
  { name: "Ranch Dressing", brand: "SuperChef", category: "HORECA", size: "267 ml", image: "photo-1473093295043-cdd812d0e601" },
];

const stats = [
  { value: "5+", label: "Partner brands" },
  { value: "62+", label: "Products distributed" },
  { value: "23+", label: "Distribution points" },
  { value: "4+", label: "Global sources" },
];

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.65, ease: [0.22, 1, 0.36, 1] as const } },
};

export default function Home() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeFilter, setActiveFilter] = useState("All");
  const filteredProducts = activeFilter === "All" ? products : products.filter((p) => p.category === activeFilter);
  const closeMenu = () => setMenuOpen(false);

  return (
    <main>
      <div className="topline"><span>Connecting Nepal with the world’s finest brands.</span><span className="topline-right"><MapPin size={13} /> Kathmandu, Nepal <span className="topline-dot" /> Sun – Fri, 10 AM – 6 PM</span></div>
      <header className="site-header">
        <a href="#home" className="brand-lockup" aria-label="Confidential Trading home">
          <span className="brand-mark">C<span>.</span></span>
          <span className="brand-name">CONFIDENTIAL <small>TRADING PVT. LTD.</small></span>
        </a>
        <button className="mobile-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label={menuOpen ? "Close menu" : "Open menu"}>{menuOpen ? <X /> : <Menu />}</button>
        <nav className={menuOpen ? "main-nav open" : "main-nav"} aria-label="Main navigation">
          {[["Home","#home"],["About","#about"],["Brands","#brands"],["Products","#products"],["Distribution","#distribution"]].map(([label,href]) => <a key={label} href={href} onClick={closeMenu}>{label}</a>)}
          <a href="#contact" className="nav-cta" onClick={closeMenu}>Let’s talk <ArrowUpRight size={15}/></a>
        </nav>
      </header>

      <section className="hero" id="home">
        <div className="hero-copy">
          <div className="eyebrow"><span className="eyebrow-line"/> YOUR TRUSTED FMCG DISTRIBUTION PARTNER</div>
          <h1>Global quality.<br/><em>Closer to home.</em></h1>
          <p className="hero-lede">We bring trusted international brands to Nepal through thoughtful sourcing, dependable imports and a distribution network built around people.</p>
          <div className="hero-actions"><a className="button button-dark" href="#brands">Discover our brands <ArrowUpRight size={17}/></a><a className="text-link" href="#about">Get to know us <ArrowDown size={15}/></a></div>
          <div className="hero-proof"><div className="proof-avatars"><span>3</span><span>N</span><span>S</span></div><div><strong>Built on trusted partnerships</strong><small>Bringing global names to local markets</small></div></div>
        </div>
        <div className="hero-visual">
          <div className="hero-photo" role="img" aria-label="Premium beverage products arranged in a bright modern setting"/>
          <div className="hero-photo-shade"/>
          <div className="hero-stamp"><Globe2 size={20}/><span>GLOBAL SOURCING</span><strong>LOCAL TRUST</strong></div>
          <div className="hero-caption"><span>01 / 04</span><span>Quality in every connection</span></div>
        </div>
        <div className="hero-index">01 — 04</div>
      </section>

      <section className="stats-band" aria-label="Our impact">
        <div className="stats-intro"><span className="eyebrow">OUR IMPACT</span><p>Small details.<br/><strong>Meaningful reach.</strong></p></div>
        {stats.map((item) => <div className="stat" key={item.label}><strong>{item.value}</strong><span>{item.label}</span></div>)}
      </section>

      <section className="section about-section" id="about">
        <div className="section-kicker"><span>01</span> WHO WE ARE</div>
        <div className="about-grid">
          <h2>We make the<br/>world feel <em>closer.</em></h2>
          <div className="about-body"><p className="lead">Good products deserve a good journey. We connect international manufacturers with businesses and consumers across Nepal.</p><p>From careful sourcing to reliable delivery, Confidential Trading works to make quality products more accessible to the markets and communities we serve.</p><a className="underlined-link" href="#distribution">How we deliver <ArrowUpRight size={16}/></a></div>
        </div>
        <div className="values-row">
          <article><span className="value-icon"><ShieldCheck/></span><h3>Quality first</h3><p>We focus on trusted products and responsible sourcing.</p></article>
          <article><span className="value-icon"><Globe2/></span><h3>Global connections</h3><p>Building meaningful partnerships with international brands.</p></article>
          <article><span className="value-icon"><PackageCheck/></span><h3>Reliable delivery</h3><p>Connecting products with the businesses that need them.</p></article>
        </div>
      </section>

      <section className="brands-section section" id="brands">
        <div className="section-heading"><div><div className="section-kicker"><span>02</span> OUR PARTNERS</div><h2>Good company.<br/><em>Great brands.</em></h2></div><p>Discover the names we’re proud to bring to Nepal. Each partnership adds something distinctive to the shelves, menus and everyday moments of our market.</p></div>
        <div className="brand-grid">
          {brands.map((brand, i) => <motion.a href="#products" className="brand-card" key={brand.name} initial="hidden" whileInView="visible" viewport={{ once: true, amount: .2 }} variants={fadeUp} transition={{ delay: i * .07 }}>
            <span className="brand-number">0{i + 1}</span><div className="brand-wordmark">{brand.name}</div><div className="brand-card-bottom"><div><span>{brand.type}</span><p>{brand.note}</p></div><span className="round-arrow"><ArrowUpRight size={18}/></span></div>
          </motion.a>)}
        </div>
      </section>

      <section className="products-section section" id="products">
        <div className="section-heading product-heading"><div><div className="section-kicker"><span>03</span> A CLOSER LOOK</div><h2>Made to be<br/><em>discovered.</em></h2></div><p>From refreshing beverages to dependable kitchen essentials, explore a selection from our growing product range.</p></div>
        <div className="product-toolbar"><div className="filter-tabs">{["All","Beverages","HORECA"].map((filter) => <button key={filter} onClick={() => setActiveFilter(filter)} className={activeFilter === filter ? "filter active" : "filter"}>{filter}</button>)}</div><span>{filteredProducts.length} FEATURED PRODUCTS</span></div>
        <div className="product-grid">
          {filteredProducts.map((product, i) => <motion.article className="product-card" key={product.name} layout initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .35, delay: i * .04 }}>
            <div className="product-image" style={{ backgroundImage: `url(https://images.unsplash.com/${product.image}?auto=format&fit=crop&w=900&q=85)` }}><span>{product.category}</span><a href="mailto:info.ctpl1@gmail.com?subject=Product%20enquiry" aria-label={`Enquire about ${product.name}`}><ArrowUpRight size={18}/></a></div>
            <div className="product-info"><span>{product.brand} · {product.size}</span><h3>{product.name}</h3></div>
          </motion.article>)}
        </div>
        <div className="catalog-note"><span>Looking for something specific?</span><a href="mailto:info.ctpl1@gmail.com?subject=Product%20catalogue%20request">Ask us about our range <ArrowUpRight size={16}/></a></div>
      </section>

      <section className="distribution-section" id="distribution">
        <div className="distribution-image"><div className="distribution-overlay"><span className="eyebrow">FROM SOURCE TO SHELF</span><strong>Every connection<br/>moves us forward.</strong></div></div>
        <div className="distribution-copy"><div className="section-kicker"><span>04</span> OUR DISTRIBUTION</div><h2>A network<br/>built on <em>trust.</em></h2><p>Strong distribution is more than moving products. It’s about dependable relationships, consistent service and understanding the needs of the market.</p><ul><li><Check size={16}/> International sourcing partnerships</li><li><Check size={16}/> Dedicated import and distribution</li><li><Check size={16}/> Connections with local businesses</li></ul><a href="#contact" className="button button-light">Partner with us <ArrowUpRight size={17}/></a></div>
      </section>

      <section className="contact-section section" id="contact">
        <div className="section-kicker"><span>05</span> START A CONVERSATION</div>
        <div className="contact-grid"><h2>Let’s make<br/>good things <em>happen.</em></h2><div className="contact-content"><p className="lead">Interested in our products, becoming a distribution partner, or exploring a brand partnership? We’d love to hear from you.</p><a className="contact-email" href="mailto:info.ctpl1@gmail.com">info.ctpl1@gmail.com <ArrowUpRight size={19}/></a><div className="contact-details"><span><Phone size={16}/> +977 9714556012</span><span><MapPin size={16}/> Kathmandu, Nepal</span></div></div></div>
      </section>

      <footer className="site-footer">
        <div className="footer-top"><a href="#home" className="brand-lockup footer-brand"><span className="brand-mark">C<span>.</span></span><span className="brand-name">CONFIDENTIAL <small>TRADING PVT. LTD.</small></span></a><p>Connecting Nepal with the world’s finest brands through reliable distribution. Quality and authenticity, delivered.</p><a className="back-top" href="#home">BACK TO TOP <ArrowUpRight size={15}/></a></div>
        <div className="footer-bottom"><span>© {new Date().getFullYear()} Confidential Trading Pvt. Ltd.</span><span> Kathmandu, Nepal</span><a href="mailto:info.ctpl1@gmail.com">Get in touch <ArrowUpRight size={14}/></a></div>
      </footer>
    </main>
  );
}
