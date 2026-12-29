// Heights live in world space. Each row is a cross-section of the valley
// at a different camera distance. The four ranges share one indexed mesh.
const vertex = `#version 300 es
precision highp float;
layout(location=0) in vec2 grid;
uniform float phase;
uniform float aspect;
uniform bool sky;
out vec3 point;
flat out int layer;

float hash(vec2 p) {
  vec3 v = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  v += dot(v,v.yzx+33.33);
  return fract((v.x+v.y)*v.z);
}
float noise(vec2 p) {
  vec2 i=floor(p), f=fract(p);
  f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
             mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float ridges(vec2 p) {
  float a=.57, value=0.;
  for(int i=0;i<7;i++){
    value+=a*(.48-abs(noise(p)*2.-1.));
    p=mat2(1.82,1.02,-1.02,1.82)*p+13.4;
    a*=.51;
  }
  return value;
}
void main() {
  layer=gl_InstanceID+1;
  if(sky){
    layer=0;
    vec2 corner=vec2(gl_VertexID==1 ? 3. : -1.,gl_VertexID==2 ? 3. : -1.);
    gl_Position=vec4(corner,.9999,1.);
    point=vec3(0.);
    return;
  }
  float distanceScale=layer==1 ? 1.8 : layer==2 ? 1. : layer==3 ? .52 : .28;
  float z=1.1-grid.y*.65;
  float x=(grid.x-.5)*2.65;
  float u=x/z;
  vec2 p=vec2(x,z)+float(layer)*5.;
  float valley=abs(z-.89+.075*noise(p*7.));
  float h;
  if(layer==1) {
    h=.035+.13*noise(p*4.)+.10*ridges(p*8.)-valley*.86;
  } else if(layer==2) {
    // A central summit, a long western shoulder and a smaller eastern spur.
    float crest=max(.378-abs(x-.322)*.97,.24-abs(x-.074)*.7);
    crest=max(crest,.27-abs(x-.64)*.75);
    crest=max(crest,.085+.09*noise(p*5.));
    vec2 folds=p*7.+vec2(noise(p*8.)*.45,noise(p*5.)*.55);
    h=crest-valley*.98+.115*ridges(folds)+.028*ridges(p*26.);
  } else if(layer==3) {
    h=-.26+.28*abs(u-.23)+.08*noise(p*5.)+.065*ridges(p*6.)-valley*.93;
  } else {
    h=-.418+.34*abs(u+.015)+.045*noise(p*9.)+.033*ridges(p*9.)-valley;
  }
  // Extend the near edge below the valley floor, including steep side slopes.
  h-=smoothstep(.82,1.,grid.y)*.6;
  point=vec3(x,h,z)*distanceScale;
  vec3 view=point-vec3(.012*phase,.014*phase,.019*phase);
  float width=clamp(aspect,1.04,2.22);
  // Recompose toward the summit on portrait screens.
  float offset=max(0.,.36-width*.197);
  gl_Position=vec4(2.*(view.x-offset*view.z)/width,2.*view.y-(.21+.64*phase)*view.z,view.z-.15,view.z);
}`;

const fragment = `#version 300 es
precision highp float;
in vec3 point;
flat in int layer;
uniform float phase;
uniform float aspect;
uniform vec2 size;
out vec4 color;
float rand(vec2 p) {
  vec3 v=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  v+=dot(v,v.yzx+33.33);
  return fract((v.x+v.y)*v.z);
}
void main() {
  vec2 uv=gl_FragCoord.xy/size+vec2(0.,.32*phase);
  vec2 sun=vec2(.61,.376+.39*phase);
  float d=length((uv-sun)*vec2(aspect,1.));
  float dawn=smoothstep(0.,.46,phase);
  float day=smoothstep(.4,1.,phase);
  float warm=dawn*(1.-day);
  vec3 mist=mix(vec3(.70,.59,.61),vec3(1.,.73,.46),dawn);
  mist=mix(mist,vec3(.83,.92,.94),day);
  float grain=rand(gl_FragCoord.xy)-.5;
  vec3 c;
  if(layer==0) {
    vec3 top=mix(vec3(.027,.077,.16),vec3(.19,.33,.49),dawn);
    vec3 mid=mix(vec3(.21,.31,.46),vec3(.68,.59,.58),dawn);
    top=mix(top,vec3(.18,.52,.78),day);
    mid=mix(mid,vec3(.55,.78,.9),day);
    c=mix(mid,top,smoothstep(.60,1.02,uv.y));
    c=mix(c,mist,1.-smoothstep(.49,.72,uv.y));
    c+=vec3(1.,.56,.26)*(.19+warm*.47)*exp(-d*5.);
    c+=vec3(1.,.72,.37)*warm*.24*exp(-d*16.);
    c=mix(c,vec3(1.,.96,.8),1.-smoothstep(.025,.028,d));
    vec2 stars=uv*vec2(aspect,1.)*72.;
    float seed=rand(floor(stars));
    float light=length(fract(stars)-vec2(.15+.7*rand(floor(stars)+2.),.15+.7*rand(floor(stars)+4.)));
    c+=step(.919,seed)*(1.-smoothstep(.01,.09,light))*(1.-dawn)*smoothstep(.58,.94,uv.y)*.87;
    // A waning moon over the eastern ridge.
    vec2 moon=(uv-vec2(.835,.829))*vec2(aspect,1.);
    float rim=1.-smoothstep(.022,.024,length(moon));
    c+=vec3(.94,.94,.82)*(1.-dawn)*(rim*smoothstep(.02,.022,length(moon-vec2(.009,.007)))+.1*exp(-length(moon)*22.));
  } else {
    vec3 normal=normalize(cross(dFdx(point),dFdy(point)));
    if(normal.z>0.) normal=-normal;
    float light=max(0.,dot(normal,normalize(vec3(-.88,.22+.68*phase,-.28))));
    float height=point.y/point.z;
    float snow=smoothstep(.08,.27,height+normal.y*.115+grain*.035);
    float edge=smoothstep(.11-.34*phase,.24-.34*phase,height);
    vec3 rock=mix(vec3(.074,.125,.206),vec3(.24,.32,.36),day);
    vec3 ice=mix(vec3(.31,.43,.61),vec3(.53,.65,.77),day);
    vec3 alpine=mix(rock,ice,snow);
    vec3 sunlight=mix(vec3(.52,.47,.48),vec3(1.,.56,.24),dawn);
    sunlight=mix(sunlight,vec3(.95,.89,.73),day);
    c=alpine+light*sunlight*(.14+snow*.32)*(.35+.65*edge);
    c+=vec3(.24,.085,.015)*edge*warm;
    if(layer>=3){
      vec3 forest=mix(vec3(.021,.069,.106),vec3(.052,.205,.17),day);
      c=forest+light*vec3(.15,.18,.145)*(.16+.84*day);
    }
    float fog=layer==1 ? .60 : layer==2 ? .09 : layer==3 ? .16 : .015;
    fog+=.26*exp(-pow(abs(uv.y-.275+.034*sin(uv.x*9.))*8.,2.))*(layer==4 ? .2 : 1.);
    c=mix(c,mix(vec3(.35,.47,.61),mist,.34+.66*dawn),fog);
    c+=warm*vec3(.38,.18,.09)*exp(-d*5.);
  }
  color=vec4(c+grain*.017,1.);
}`;

export function mountLandscape(canvas: HTMLCanvasElement) {
  const gl=canvas.getContext("webgl2",{alpha:false, antialias:false, powerPreference:"low-power"});
  if (!gl) return;
  const program=gl.createProgram();
  const vertices=gl.createBuffer(), indices=gl.createBuffer();
  const dispose = () => {
    canvas.classList.remove("ready");
    gl.useProgram(null);
    gl.deleteBuffer(vertices);
    gl.deleteBuffer(indices);
    gl.deleteProgram(program);
  };
  if (!program || !vertices || !indices) { dispose(); return; }
  for (const [kind,source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]] as const) {
    const shader=gl.createShader(kind);
    if (!shader) { dispose(); return; }
    gl.shaderSource(shader,source);
    gl.compileShader(shader);
    gl.attachShader(program,shader);
    gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) { dispose(); return; }
  gl.useProgram(program);
  const small=innerWidth<760 || navigator.hardwareConcurrency<=4;
  const nx=small ? 256 : 640, ny=small ? 72 : 172;
  const coords=new Float32Array((nx+1)*(ny+1)*2);
  const mesh=new Uint32Array(nx*ny*6);
  let k=0;
  for (let y=0;y<=ny;y++) for(let x=0;x<=nx;x++){
    const i=y*(nx+1)+x;
    coords[2*i]=x/nx;
    coords[2*i+1]=y/ny;
    if(x<nx && y<ny){
      mesh[k++]=i;
      mesh[k++]=i+1;
      mesh[k++]=i+nx+1;
      mesh[k++]=i+nx+1;
      mesh[k++]=i+1;
      mesh[k++]=i+nx+2;
    }
  }
  gl.bindBuffer(gl.ARRAY_BUFFER,vertices);
  gl.bufferData(gl.ARRAY_BUFFER,coords,gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indices);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,mesh,gl.STATIC_DRAW);
  gl.enable(gl.DEPTH_TEST);
  const sky=gl.getUniformLocation(program,"sky");
  const phase=gl.getUniformLocation(program,"phase");
  const size=gl.getUniformLocation(program,"size");
  const aspect=gl.getUniformLocation(program,"aspect");
  let frame=0, lastPhase=-1;
  // Draw only on invalidation. No animation loop runs while reading the page.
  const draw=()=>{
    frame=0;
    const {top,width,height}=canvas.getBoundingClientRect();
    if (document.hidden || top+height<=0 || top>=innerHeight || !height || !width || gl.isContextLost()) return;
    const scale=Math.min(devicePixelRatio,small ? 1 : 1.5,2100/width);
    const w=Math.round(width*scale),h=Math.round(height*scale);
    const progress=Math.min(1,Math.max(0,-top/(height*.42)));
    if (canvas.width===w && canvas.height===h && progress===lastPhase) return;
    lastPhase=progress;
    if (canvas.width!==w || canvas.height!==h) {canvas.width=w; canvas.height=h;}
    gl.viewport(0,0,w,h);
    gl.uniform2f(size,w,h);
    gl.uniform1f(aspect,w/h);
    gl.uniform1f(phase,progress);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform1i(sky,1);
    gl.drawArrays(gl.TRIANGLES,0,3);
    gl.uniform1i(sky,0);
    gl.drawElementsInstanced(gl.TRIANGLES,mesh.length,gl.UNSIGNED_INT,0,4);
    canvas.classList.add("ready");
  };
  const schedule=()=>{ if(!frame) frame=requestAnimationFrame(draw); };
  const lost=()=>canvas.classList.remove("ready");
  const observer=new ResizeObserver(schedule);
  observer.observe(canvas);
  canvas.addEventListener("webglcontextlost",lost);
  window.addEventListener("scroll",schedule,{passive:true});
  document.addEventListener("visibilitychange",schedule);
  schedule();
  return ()=>{
    observer.disconnect();
    cancelAnimationFrame(frame);
    window.removeEventListener("scroll",schedule);
    document.removeEventListener("visibilitychange",schedule);
    canvas.removeEventListener("webglcontextlost",lost);
    dispose();
  };
}
