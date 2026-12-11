# Publishing and Rollback

## Page and section workflow

Visual Studio saves validated section configuration in `Page.draft_config`. Publishing copies the complete draft configuration to `Page.published_config` in a database transaction. Page section revisions support restoration as draft-only changes; restoring a revision never publishes it automatically.

## Dashboard manager workflow

Supported content managers use `ManagedContentDraft` and `ManagedContentRevision` to isolate edits:

- Saving a service, product, team profile, article, homepage setting or slide, About section, navigation item, Site Settings, or SEO setting creates or updates a draft.
- The live model row remains unchanged until Publish.
- Private draft previews render the actual public component and are marked `noindex,nofollow`.
- Publishing applies the draft payload and records the important published baseline/action in activity history.
- Unpublish and staged deletion remain explicit publish operations.
- Revision restore replaces the draft payload only. It does not change the live row or automatically publish.

Supported modules are: Services, Products, Team, Articles, About sections, Homepage, Homepage slides, Navigation, Site Settings, and SEO. Theme publishing continues to use the existing ThemeSettings draft/preview/publish workflow. Site-wide header and footer fields are included in the Site Settings draft workflow.

## Media workflow

Media Library uploads are stored in `MediaAsset`. Existing image assets can be selected through the manager image-field picker and through the Visual Studio picker. The library supports search and media-type filtering, image dimensions, file size/type metadata, safe placement assignments, and video preview metadata. Direct Studio URL-entry fields remain available as fallback, but normal image selection does not require manual URL entry.

## Deployment and rollback

CMS publishing does not trigger code deployment. Code and migration changes use GitHub Actions. Restore previous CMS revisions through the relevant manager history or Page revision controls, then publish explicitly when approved.
