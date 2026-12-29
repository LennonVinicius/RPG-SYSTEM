// All new scene and map media target a Full HD, landscape output.
// Keep older maps intact: never stretch a tactical grid or auto-crop an existing asset.
export const STAGE_ASPECT=16/9
export const STAGE_WIDTH=1920
export const PORTRAIT_MAX_EDGE=1440
export const STAGE_LABEL='16:9 · 1920 × 1080 recomendado'
export function validateStageVideo(file:File,freeAspect=false):Promise<void>{
 return new Promise((resolve,reject)=>{
  const video=document.createElement('video'),url=URL.createObjectURL(file)
  let finished=false
  const complete=(error?:string)=>{
   if(finished)return;finished=true;window.clearTimeout(timer);video.onloadedmetadata=null;video.onerror=null;video.removeAttribute('src');video.load();URL.revokeObjectURL(url)
   if(error)reject(new Error(error));else resolve()
  }
  const timer=window.setTimeout(()=>complete('Não foi possível ler o vídeo. Exporte novamente em MP4 (H.264) ou WebM (VP9).'),10000)
  video.preload='metadata'
  video.onloadedmetadata=()=>{
   const {videoWidth:w,videoHeight:h}=video
   if(!w||!h||(!freeAspect&&Math.abs(w/h-STAGE_ASPECT)/STAGE_ASPECT>.01)){complete('O vídeo precisa ser horizontal 16:9. Exporte em 1920 × 1080 ou 1280 × 720.');return}
   complete()
  }
  video.onerror=()=>complete('Vídeo incompatível com este navegador. Use MP4 (H.264) ou WebM (VP9).')
  video.src=url
 })
}
