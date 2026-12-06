from mkt_flow_p0.wp_draft_staging import _slug, _legacy_slug

SOURCE = "https://example.com/teste"
TITLE = "Teste de Integração 4D.5"

print("Modern slug:", _slug(TITLE, SOURCE))
print("Legacy slug:", _legacy_slug(TITLE, SOURCE))
