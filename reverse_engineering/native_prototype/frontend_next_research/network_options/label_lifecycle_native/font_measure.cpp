#include "font_measure.hpp"
#include <cstring>
namespace eqoa::ntgui_label {
namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
}
Status measure_font(FontMeasurement& context,Id id,Word scale,Word spacing,Word (&bounds)[4]) noexcept {
 auto fail=[&](Status s){if(context.status==Status::Ok)context.status=s;return context.status;};
 if(context.status!=Status::Ok)return context.status;
 if(context.busy)return fail(Status::Reentrant);
 if(!context.state||!context.resolve||!id)return fail(Status::MissingService);
 if(!span(context.state,sizeof(*context.state))||context.font.size>0x7fffffff||!span(context.font.data,context.font.size))return fail(Status::InvalidOwnedInput);
 if(overlap(&context,sizeof(context),bounds,sizeof(bounds))||overlap(context.state,sizeof(*context.state),bounds,sizeof(bounds))||overlap(&context,sizeof(context),context.state,sizeof(*context.state))||overlap(context.font.data,context.font.size,bounds,sizeof(bounds))||overlap(context.font.data,context.font.size,&context,sizeof(context))||overlap(context.font.data,context.font.size,context.state,sizeof(*context.state)))return fail(Status::InvalidOwnedInput);
 context.busy=true;struct Guard{FontMeasurement&c;~Guard(){c.busy=false;}} guard{context};
 String text{};bool resolved=context.resolve(context.user,id,text);if(context.status!=Status::Ok)return context.status;if(!resolved)return fail(Status::ServiceFailure);
 if(text.id!=id||text.bytes>4096||!span(text.data,text.bytes)||overlap(text.data,text.bytes,bounds,sizeof(bounds))||overlap(text.data,text.bytes,&text,sizeof(text))||overlap(text.data,text.bytes,&context,sizeof(context))||overlap(text.data,text.bytes,context.state,sizeof(*context.state)))return fail(Status::InvalidOwnedInput);
 float fscale;std::int32_t ispace;std::memcpy(&fscale,&scale,4);std::memcpy(&ispace,&spacing,4);
 ntgui_text::Measure measured;
 auto next=*context.state;
 // The original cold sentinels force these setters on the first query. The
 // frozen shared-cache owner admits configured state only, so perform those
 // two exact initial updates before entering it. Other cache values retain
 // that owner's bounds; equal raw spacing keeps its existing pixel spacing.
 if(next.cached_scale==-1.0f){next.cached_scale=fscale;next.effective_scale=fscale;}
 if(next.cached_spacing==0x7fffffff){next.cached_spacing=ispace;next.pixel_spacing=ispace/16;}
 if(ntgui_text_draw::measure(next,context.font,{text.data,text.bytes},fscale,ispace,measured)!=ntgui_text_draw::Status::Ok)return fail(Status::MeasurementBoundary);
 const float height=float(measured.height),width=float(measured.width);Word h,w;std::memcpy(&h,&height,4);std::memcpy(&w,&width,4);
 *context.state=next;bounds[0]=0;bounds[1]=h;bounds[2]=0;bounds[3]=w;return Status::Ok;
}
}
