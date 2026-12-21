"""Apply Xbox-only rendering changes without editing the archived reference."""
from pathlib import Path


def stage_buttons(code,replace):
    """Install supplied ARGB art in the private renderer copy, never in FRT9."""
    here=Path(__file__).resolve().parent
    (code/'pad_icons.h').write_bytes((here.parent/'src/pad_icons.h').read_bytes())
    renderer=code/'renderer.cpp'
    source=replace(renderer.read_text(),'#include "renderer.hpp"',
                   '#include "renderer.hpp"\n#include "pad_icons.h"')
    # Both anonymous helpers are exclusive to the superseded circular key.
    start=source.index('namespace {\nvoid shade(')
    end=source.index('void Renderer::clear(',start)
    source=source[:start]+source[end:]
    start=source.index('void Renderer::xbox_button(')
    end=source.index('void Renderer::fade(',start)
    renderer.write_text(source[:start]+(here/'pad_button.inc').read_text()+'\n'+source[end:])


def panels(work,runtime,replace):
    header=Path(__file__).with_name('panel_cache.hpp')
    (work/header.name).write_bytes(header.read_bytes())
    runtime='#include "panel_cache.hpp"\n'+runtime
    runtime=replace(runtime,'void legal_draw(const startup::LegalDraw& d,void*){','''using frontiers::PanelCache;
PanelCache panel_cache{};
void legal_draw(const startup::LegalDraw& d,void*){
    if(d.opacity==1 && panel_cache.kind==PanelCache::Logo){
        if(d.x==0)panel_cache.restore(*state.render,PanelCache::Logo);
        return;
    }''')
    runtime=replace(runtime,'d.opacity,d.flags,0,0,d.blend);','''d.opacity,d.flags,0,0,d.blend);
    if(d.x==320 && d.opacity==1)panel_cache.store(*state.render,PanelCache::Logo);''')
    runtime=replace(runtime,'auto&w=state.windows[5];ui_geometry::rect(geometry(),0x20,-1,-1,642,450,1,3);',
        '''auto&w=state.windows[5];
    if(!w.open || w.opacity<1 || !panel_cache.restore(*state.render,PanelCache::Agreement)){
        ui_geometry::rect(geometry(),0x20,-1,-1,642,450,1,3);''')
    runtime=replace(runtime,'    draw_window(w);draw_frame(w,d.frame_x,d.frame_row,d.frame_width,d.frame_rows,0);',
        '''        draw_window(w);draw_frame(w,d.frame_x,d.frame_row,d.frame_width,d.frame_rows,0);
        if(w.open && w.opacity==1)panel_cache.store(*state.render,PanelCache::Agreement);
    }''')
    # The original sends both main and child draw lists. At 640x448 the larger
    # foreground panel bisects the parent's heading and leaves bits of border.
    # Keep the same native title and make it belong to the visible panel.
    runtime=replace(runtime,'using K=options::DrawKind;using R=options::RichText;auto&w=window(c.window);',
        '''using K=options::DrawKind;using R=options::RichText;auto&w=window(c.window);
    if((state.opts.tab>=0 || state.opts.confirmation_visible) && c.window==options::Window::Main)return;
    if(c.kind==K::Window && c.window==options::Window::Child){
        const auto original=w.title;
        w.title=window(options::Window::Main).title;
        draw_window(w);
        w.title=original;
        return;
    }''')
    return runtime
