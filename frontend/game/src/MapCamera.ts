export type Camera={zoom:number;x:number;y:number}
export const fitCamera:Camera={zoom:1,x:.5,y:.5}
const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(max,n))
export function normalizeCamera(value?:Camera):Camera{
 if(!value||![value.zoom,value.x,value.y].every(Number.isFinite))return fitCamera
 return {zoom:clamp(value.zoom,1,12),x:clamp(value.x,0,1),y:clamp(value.y,0,1)}
}
export function cameraGeometry(view:{w:number;h:number},ratio:number,camera?:Camera,fixedWidth?:number){
 const c=normalizeCamera(camera),baseWidth=fixedWidth??Math.min(view.w,view.h*ratio),width=baseWidth*(fixedWidth!==undefined?1:c.zoom),height=width/ratio
 const axis=(size:number,frame:number,pos:number)=>size<=frame?(frame-size)/2:clamp(frame/2-pos*size,frame-size,0)
 return {width,height,left:axis(width,view.w,c.x),top:axis(height,view.h,c.y)}
}
export function cameraAtZoom(view:{w:number;h:number},ratio:number,old:Camera,zoom:number,anchor={x:view.w/2,y:view.h/2}):Camera{
 const next=normalizeCamera({...old,zoom}),before=cameraGeometry(view,ratio,old),after=cameraGeometry(view,ratio,next)
 if(!before.width||!after.width||next.zoom===1)return fitCamera
 const x=(anchor.x-before.left)/before.width,y=(anchor.y-before.top)/before.height
 return normalizeCamera({zoom:next.zoom,x:x+(view.w/2-anchor.x)/after.width,y:y+(view.h/2-anchor.y)/after.height})
}
export function cameraPan(view:{w:number;h:number},ratio:number,old:Camera,dx:number,dy:number,fixedWidth?:number):Camera{
 const g=cameraGeometry(view,ratio,old,fixedWidth)
 if(!g.width||!g.height)return old
 return normalizeCamera({...old,x:(view.w/2-g.left-dx)/g.width,y:(view.h/2-g.top-dy)/g.height})
}
