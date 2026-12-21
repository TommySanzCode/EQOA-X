"""Generate narrow native title metrics from the source-validated original font."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def main():
    src = HERE / 'assets/arialui/arialui_fidelity_metrics.json'
    metrics = json.loads(src.read_text())
    glyphs = metrics['glyphs']
    assert [g['code_unit'] for g in glyphs] == list(range(32, 127))
    assert metrics['source_glyph_height'] == 21
    assert all(g['draw_advance'] == g['bitmap_width'] + 1 for g in glyphs)
    widths = ','.join(str(g['draw_advance']) for g in glyphs)
    target = HERE / 'native/title_font_metrics.hpp'
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        '// Generated from assets/arialui/arialui_fidelity_metrics.json.\n'
        '// Source SHA256: ' + hashlib.sha256(src.read_bytes()).hexdigest() + '\n'
        '#ifndef EQOA_FRONTEND_TITLE_FONT_METRICS_HPP\n'
        '#define EQOA_FRONTEND_TITLE_FONT_METRICS_HPP\n'
        'namespace eqoa_frontend {\n'
        'static const unsigned char title_ascii_advance[95] = {' + widths + '};\n'
        'static const int title_font_height = 21;\n'
        '}\n#endif\n', encoding='utf-8')
    print(str(target))

if __name__ == '__main__':
    main()
