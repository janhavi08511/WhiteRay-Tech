# Database Schema Summary

Core CMS entities include:

- `accounts.CustomUser`: authentication and profile fields; CMS access is tied to one configured active superuser
- `home.HomePage`: editable home-page hero and overview settings, including About and Team section visibility
- `home.HomeHeroSlide`: ordered full-screen hero carousel slides with background images and individual content
- `about.AboutSection`: ordered company sections
- `services.Service`: service records, card cover images, and optional icon images
- `products.Product` and `products.ProductImage`: products, card visuals, and galleries
- `team.TeamMember`: public team records
- `content.Article`, `ContentCategory`, `ContentTag`: article publishing
- `page_builder.Page`: dynamic pages
- `page_builder.PageSection`: visual Studio sections
- `page_builder.SectionRevision`: snapshots
- `page_builder.PageRedirect`: preserved URL redirects
- `navigation.NavigationItem`: menus
- `media_manager.MediaAsset`: uploaded assets
- `theme.ThemeSettings`: public theme
- `seo.SEOSettings`: global SEO
- `site_settings.SiteSettings`: brand and contact settings, editable Contact page hero, contact details, hours, and map controls, About/Team page copy and visibility, reusable highlight cards, and homepage section controls
- `activity_logs.ActivityLog`: administrative audit events
- `dashboard.DeploymentRecord`: deployment dispatch history

Page sections save supported presentation settings in their JSON configuration: safe animation and hover presets, responsive visibility, image fit/position/ratio and overlay, spacing, component items, and gallery autoplay/interval/direction/transition speed. Visual Studio drafts are previewed against the public templates; publishing and revision restoration are available from the Studio.

`HomePage` also stores hero-carousel autoplay, interval, direction, and transition speed. `SiteSettings` stores the header notice/CTA and editable footer headings.

About and Team reuse the existing `AboutSection` and `TeamMember` records. About Manager controls ordered company story, statistics, process, and highlight sections; Team Manager controls ordered profiles. Their existing managed-draft workflow supports preview and explicit publish. Site Settings drafts can be previewed for About and Team, and Home Manager can show or hide the homepage About and Team sections. The dashboard sidebar navigation scrolls independently on shorter viewports.

The Contact page reuses its Visual Website Studio `Page` and contact `PageSection`. Site Settings controls its hero copy, information/form headings, detail labels, office hours, map visibility/embed URL, and submit button. Contact inquiries continue to use `ContactInquiry`; the public form includes a server-validated session challenge and consent checkbox. Website Settings drafts can preview the Contact page before publishing.

Run `python manage.py migrate` to apply schema changes. Migration history must be reviewed and backward-tested before production deployment.
