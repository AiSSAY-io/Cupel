// Copyright © 2026 AiSSAY, Inc. All rights reserved.
// Use is governed by the LICENSE file that ships with this copy.
//
// cupel3d.js — the bead, drawn (20.7.0). A cupel is the small cup a fire assay uses; what is left in it at the end is
// a bright bead of metal. That bead is the creature: a drop of light sitting in its cup, drawn live by one fragment
// shader on one triangle. No library: nothing is loaded beside this file, and nothing from a network.
//
// The rules of the page hold here exactly as they did for the creature this replaces:
//   - the colour is the assistant's own pick, one of eight, and it is the bead's light. With no colour the bead is
//     unlit silver. The software maps no colour to anything: there is no table here from a colour to a mood;
//   - two eyes, no mouth, no expression the software chose. Blinking, glancing, breathing and the answer to a touch
//     are existence, not interpretation, and they are the same whatever the assistant wrote;
//   - nothing in here reads the mood word, the state, or anything the assistant wrote. The page hands this module a
//     colour name and three facts (asleep, would like to talk, touched) and nothing else.
//
// The page's contract: window.CUPEL3D = {mount} when WebGL 2 is here, else null, then a 'cupel3d' event. mount() gives
// {canvas, attach(el), detach(), setColour(name), setState({asleep, wave}), bounce(), resize(), hit(x, y), still(...), release()}.

const K = { CH:0.50, CR1:0.50, CR2:0.72, CRR:0.045, DR:0.86, DDEP:0.20, BR:0.52, TY:0.78 };   // one set of sizes for the shader and the script
const f4 = x => x.toFixed(4);
// the eight colours an assistant can pick (ring.py MOOD_COLOURS), as light: the body of the bead, and the hotter light at its core
export const LIGHT = {
  red:[1.00,0.045,0.030], orange:[1.00,0.14,0.020], yellow:[1.00,0.58,0.08], green:[0.10,0.80,0.16],
  blue:[0.07,0.22,1.00], purple:[0.30,0.08,1.00], pink:[1.00,0.16,0.42], grey:[0.72,0.78,0.90]
};
export const HOT = {
  red:[1.00,0.34,0.12], orange:[1.00,0.55,0.16], yellow:[1.00,0.92,0.55], green:[0.60,1.00,0.50],
  blue:[0.46,0.76,1.00], purple:[0.76,0.58,1.00], pink:[1.00,0.60,0.74], grey:[1.00,0.98,0.95]
};
const FRAG = `#version 300 es
precision highp float;
out vec4 outCol;
uniform vec2 uRes; uniform float uT; uniform vec3 uCol; uniform vec3 uHot; uniform float uLit; uniform float uHeat;
uniform vec2 uGaze; uniform float uBlink; uniform float uSleep; uniform float uSquash; uniform float uWob;
uniform float uPx; uniform vec2 uCtr; uniform float uSway; uniform vec4 uDrop[3]; uniform vec4 uSpark[14];

const vec3 BG = vec3(11.,12.,16.)/255.;          // the page colour: where no light falls, the canvas is the page
const float SP = 0.224951, CP = 0.974370;        // the camera looks down 13 degrees
const float DIST = 9.0;
const vec3 TARGET = vec3(0.,${f4(K.TY)},0.);
const float CH = ${f4(K.CH)}, CR1 = ${f4(K.CR1)}, CR2 = ${f4(K.CR2)}, CRR = ${f4(K.CRR)};   // the cup: height, foot, lip, edge round
const float DR = ${f4(K.DR)}, DDEP = ${f4(K.DDEP)};                                         // its dish
const float BR = ${f4(K.BR)};                                                               // the bead
const vec3 KEY = vec3(-0.5323, 0.7259, 0.4355);  // one soft window, up and to the left
const vec3 CAU = vec3(0.5294, -0.4765, 0.7023);  // where that window's light gathers on the far side of the glass
vec3 gBC, gBR;

float hash31(vec3 p){ p = fract(p*0.1031); p += dot(p, p.zyx+31.32); return fract((p.x+p.y)*p.z); }
float hash21(vec2 p){ vec3 q = fract(vec3(p.xyx)*0.1031); q += dot(q, q.yzx+33.33); return fract((q.x+q.y)*q.z); }
float vnoise(vec3 p){
  vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(mix(hash31(i),hash31(i+vec3(1,0,0)),f.x), mix(hash31(i+vec3(0,1,0)),hash31(i+vec3(1,1,0)),f.x), f.y),
             mix(mix(hash31(i+vec3(0,0,1)),hash31(i+vec3(1,0,1)),f.x), mix(hash31(i+vec3(0,1,1)),hash31(i+vec3(1,1,1)),f.x), f.y), f.z);
}
float fbm(vec3 p){ float a = .5, s = 0.; for(int i=0;i<3;i++){ s += a*vnoise(p); p = p*2.03+vec3(11.7,3.1,5.3); a *= .5; } return s/.875; }
float smin(float a, float b, float k){ float h = clamp(.5+.5*(b-a)/k,0.,1.); return mix(b,a,h)-k*h*(1.-h); }
float sdRB(vec2 p, vec2 b, float r){ vec2 d = abs(p)-b+r; return length(max(d,0.))+min(max(d.x,d.y),0.)-r; }
float sdCone(vec3 p, float h, float r1, float r2){
  vec2 q = vec2(length(p.xz), p.y), k1 = vec2(r2,h), k2 = vec2(r2-r1,2.*h);
  vec2 ca = vec2(q.x-min(q.x,(q.y<0.)?r1:r2), abs(q.y)-h);
  vec2 cb = q-k1+k2*clamp(dot(k1-q,k2)/dot(k2,k2),0.,1.);
  float s = (cb.x<0. && ca.y<0.) ? -1. : 1.;
  return s*sqrt(min(dot(ca,ca),dot(cb,cb)));
}
float dBead(vec3 p){
  vec3 q = p-gBC;
  q.xz /= 1.+.085*smoothstep(.35,-1.,q.y/gBR.y);        // heavier low down, like a drop resting in its cup
  float k0 = length(q/gBR), k1 = max(length(q/(gBR*gBR)), 1e-4);
  float d = k0*(k0-1.)/k1;
  d += uWob*0.008*sin(q.x*5.+uT*1.9)*sin(q.y*4.3-uT*1.4)*sin(q.z*4.7+uT*1.1);
  for(int i=0;i<3;i++){ vec4 s = uDrop[i]; if(s.w>0.001) d = smin(d, length(p-s.xyz)-s.w, 0.11); }
  return d;
}
float dCup(vec3 p){
  float body = sdCone(p-vec3(0.,CH*.5,0.), CH*.5-CRR, CR1-CRR, CR2-CRR)-CRR;
  float dish = length(p-vec3(0.,CH-DDEP+DR,0.))-DR;
  return -smin(-body, dish, 0.03);
}
vec3 nBead(vec3 p){ const vec2 e = vec2(.0015,-.0015); return normalize(e.xyy*dBead(p+e.xyy)+e.yyx*dBead(p+e.yyx)+e.yxy*dBead(p+e.yxy)+e.xxx*dBead(p+e.xxx)); }
vec3 nCup(vec3 p){ const vec2 e = vec2(.0015,-.0015); return normalize(e.xyy*dCup(p+e.xyy)+e.yyx*dCup(p+e.yyx)+e.yxy*dCup(p+e.yxy)+e.xxx*dCup(p+e.xxx)); }
float aoScene(vec3 p, vec3 n){ float o = 0., s = 1.; for(int i=1;i<=4;i++){ float h = .036*float(i); o += (h-min(dBead(p+n*h),dCup(p+n*h)))*s; s *= .7; } return clamp(1.-2.2*o,0.,1.); }
float shadowCup(vec3 ro, vec3 rd, float maxt){
  float res = 1., t = .03;
  for(int i=0;i<16;i++){ float h = dCup(ro+rd*t); res = min(res, 2.2*h/t); t += clamp(h,.04,.60); if(res<.02 || t>maxt) break; }
  return clamp(res,0.,1.);
}
float shadowBead(vec3 ro, vec3 rd){
  float res = 1., t = .03;
  for(int i=0;i<12;i++){ float h = dBead(ro+rd*t); res = min(res, 6.*h/t); t += clamp(h,.04,.25); if(res<.02 || t>2.2) break; }
  return clamp(res,0.,1.);
}
float keyBox(vec3 r){            // the window, seen in a reflection: two panes
  vec3 kr = normalize(cross(vec3(0.,1.,0.), KEY)), ku = cross(KEY, kr);
  float a = dot(r,kr), b = dot(r,ku);
  return smoothstep(.30,.25,abs(a))*smoothstep(.43,.38,abs(b))*step(0.,dot(r,KEY))*(1.-.6*smoothstep(.020,.008,abs(a+.02)));
}
vec3 room(vec3 r, vec3 glow){    // a dark room: light above, a cool strip to the right, the pale cup below
  vec3 c = vec3(.016,.017,.022);
  c += vec3(.36,.37,.42)*smoothstep(.15,1.,r.y);
  c += vec3(.50,.60,.95)*smoothstep(.90,.985,dot(r,normalize(vec3(.85,.22,.38))))*.6;
  c += vec3(.26,.25,.23)*smoothstep(-.10,-.80,r.y);
  c += glow*smoothstep(-.15,-.90,r.y)*.7;
  return c;
}
vec3 aces(vec3 x){ return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }

void main(){
  vec2 fc = gl_FragCoord.xy;
  vec3 fwd = vec3(0.,-SP,-CP), up = vec3(0.,CP,-SP);
  vec3 ro = TARGET-fwd*DIST;
  vec2 s = (fc-uCtr)/uPx;
  vec3 rd = normalize(fwd*DIST+vec3(s.x,0.,0.)+up*s.y);

  gBR = BR*vec3(1.+.55*uSquash, 1.-uSquash, 1.+.55*uSquash);
  gBC = vec3(uSway, CH-DDEP+gBR.y-.010, 0.);
  vec3 glow = mix(uCol,uHot,.30)*uLit*uHeat;      // the light the bead throws on everything else

  // find the surface; a ray that only just misses still counts for part of a pixel, which keeps the outline smooth
  int hit = 0, mNear = 0; float tHit = -1., cov = 1., dmn = 1e9, tmn = 0.;
  vec3 oc = ro-vec3(0.,.9,0.); float b = dot(oc,rd), h = b*b-(dot(oc,oc)-1.6*1.6);
  if(h>0.){
    h = sqrt(h); float t = max(-b-h,0.), t1 = -b+h;
    for(int i=0;i<84;i++){
      vec3 p = ro+rd*t; float db = dBead(p), dc = dCup(p), d = min(db,dc);
      if(d<dmn){ dmn = d; tmn = t; mNear = db<dc ? 1 : 2; }
      if(d<.0012){ tHit = t; hit = mNear; break; }
      t += d*.9; if(t>t1) break;
    }
    if(hit==0 && mNear!=0){ float pix = 1.25*tmn/(DIST*uPx); if(dmn<pix){ hit = mNear; tHit = tmn; cov = 1.-dmn/pix; } }
  }

  vec3 radG = vec3(0.);                            // the bench: dark, seen only where light lands on it
  if((hit==0 || cov<1.) && rd.y<-1e-4){
    vec3 p = ro+rd*(-ro.y/rd.y); float r = length(p.xz);
    if(r<7.){
      vec3 L = gBC-p; float d2 = dot(L,L), dl = sqrt(d2); L /= dl;
      float sh = (uLit>.01 && r<3.4) ? shadowCup(p+vec3(0.,.004,0.), L, dl-BR) : 1.;
      float stand = smoothstep(CR1*.90,CR1*1.55,r);                        // the dark where the cup stands
      vec3 g = glow*(1./(.30+1.1*d2))*max(L.y,0.)*sh*1.5;
      g += glow*.115*exp(-r*r*.42)*stand;
      g += vec3(.75,.80,1.)*.110*exp(-r*r*.20)*stand;
      radG = g*.30*(.94+.12*vnoise(vec3(p.xz*2.7,0.)));
    }
  }

  vec3 radS = vec3(0.);
  if(hit==1){
    vec3 p = ro+rd*tHit, n = nBead(p), q = (p-gBC)/gBR, rf = reflect(rd,n);
    float ndv = clamp(dot(n,-rd),0.,1.);
    // the light inside: thick coloured glass, hottest low in the middle, with slow veins of brighter light
    vec3 pin = q+refract(rd,n,.72)*.42;
    vec3 warp = vec3(fbm(pin*1.3+3.1), fbm(pin*1.3-7.7), 0.);
    float nn = fbm(pin*1.9+vec3(0.,-uT*.06,uT*.025)+.9*warp);
    float ridge = pow(1.-abs(2.*nn-1.),5.);
    vec3 deep = uCol*uCol*.50+uCol*.06;
    float core = smoothstep(.60,1.,ndv), low = smoothstep(.9,-.8,q.y);
    vec3 em = mix(deep, uCol, smoothstep(.05,.70,ndv));
    em = mix(em, uHot, core*core*(.26+.42*low));
    em *= .88+.16*nn;
    em += uHot*ridge*.24*(.30+.70*core);
    vec3 pin2 = q+refract(rd,n,.72)*.85;                                   // a second, deeper layer of veins
    float n2 = fbm(pin2*1.5+vec3(4.2,-uT*.04,1.7));
    em += uHot*pow(1.-abs(2.*n2-1.),4.)*.10*core;
    em += uHot*pow(max(dot(n,CAU),0.),5.)*.30;
    em += mix(uCol,uHot,.55)*pow(1.-ndv,6.)*.95;                           // a thin bright limb
    em *= 1.05*uHeat;
    // unlit, it is a bead of satin silver: soft light from above, a blurred hint of the room, the window
    vec3 env = room(rf, glow);
    float kb = keyBox(rf), fres = pow(1.-ndv,2.6), hemi = .5+.5*n.y;
    vec3 silver = vec3(.165,.17,.185)*(.25+.95*hemi*hemi)+env*.22;
    silver += vec3(1.,.98,.95)*(kb*.95+pow(max(dot(rf,KEY),0.),14.)*.30);
    silver *= (.96+.06*nn)*(.70+.30*smoothstep(0.,.5,ndv));
    vec3 lit = em+env*(.04+.22*fres)+vec3(1.,.98,.95)*kb*.55;
    vec3 body = mix(silver, lit, uLit);
    // the face: two dark eyes, turned toward whoever is looking
    vec3 fd = normalize(ro-gBC); fd = normalize(vec3(fd.x, fd.y*.35, fd.z));
    vec3 fr = normalize(cross(vec3(0.,1.,0.),fd)), fu = cross(fd,fr), nq = normalize(q);
    float front = smoothstep(.10,.30,dot(nq,fd));
    vec2 fuv = vec2(dot(nq,fr), dot(nq,fu))-uGaze*vec2(.15,.10)-vec2(0.,.055);
    float sx = fuv.x<0. ? -1. : 1.;
    vec2 e = vec2(abs(fuv.x)-.248, fuv.y);
    float shut = max(uBlink,uSleep);
    float hw = mix(.088,.104,shut), hh = mix(.160,.017,shut);
    e.y += .042*uSleep*(1.-clamp(e.x*e.x/(hw*hw),0.,1.));
    float d = sdRB(e, vec2(hw,hh), min(hw,hh));
    float aa = 1.6/(uPx*BR), m = smoothstep(aa,-aa,d)*front;
    vec2 lc = vec2(fuv.x-sx*.248, fuv.y);
    float open = 1.-shut;
    vec3 eye = vec3(.007,.006,.010)+mix(uCol,uHot,.4)*uLit*.11*smoothstep(.02,-.17,lc.y);
    eye += vec3(1.,.98,.95)*smoothstep(.041,.027,length((lc-vec2(-.027,.072))*vec2(1.,.82)))*1.35*open;
    body *= 1.-.22*smoothstep(.05,0.,d)*(1.-m)*front;
    radS = mix(body, eye, m);
  } else if(hit==2){
    vec3 p = ro+rd*tHit, n = nCup(p);
    vec3 alb = vec3(.80,.77,.72)*(.88+.16*vnoise(p*42.))*(.94+.10*vnoise(p*120.));
    alb *= 1.-.30*smoothstep(.80,.93,vnoise(p*64.+9.));                     // bone ash has dark specks in it
    float inDish = smoothstep(.55,.9,n.y)*smoothstep(.60,.36,length(p.xz));
    alb = mix(alb, alb*vec3(.80,.66,.46), inDish*.55);                    // the stain a cupel keeps where the metal sat
    alb *= 1.-.04*(1.-smoothstep(.2,.6,abs(n.y)))*(.5+.5*sin(p.y*150.));    // turning marks on the wall
    vec3 L = gBC-p; float d2 = dot(L,L); L *= inversesqrt(d2);
    float ao = aoScene(p,n);
    vec3 li = glow*(1./(.10+1.5*d2))*clamp((dot(n,L)+.30)/1.30,0.,1.)*2.0*mix(.5,1.,ao);
    li += vec3(.55,.62,.85)*(.016+.040*clamp(.5+.5*n.y,0.,1.))*ao;
    float kd = clamp((dot(n,KEY)+.45)/1.45,0.,1.);
    li += vec3(1.,.95,.88)*kd*kd*.21*shadowBead(p+n*.004, KEY);
    radS = alb*li*(.52+.48*smoothstep(0.,CH*.9,p.y));
  }
  vec3 rad = hit==0 ? radG : mix(radG, radS, cov);
  float onBead = hit==1 ? cov : 0.;
  // the air around the bead
  vec3 toC = gBC-ro; float tc = max(dot(toC,rd),0.), edge = max(length(toC-rd*tc)-BR,0.);
  rad += glow*(.50*exp(-edge*8.)+.10*exp(-edge*2.6))*(hit==2 ? .20 : mix(.55,.10,onBead));
  // sparks
  for(int i=0;i<14;i++){ vec4 k = uSpark[i]; if(k.w>.001){ vec2 dd = fc-k.xy; float r2 = dot(dd,dd)/(k.z*k.z); rad += uHot*k.w*(exp(-r2)*2.0+exp(-r2*.12)*.10); } }
  // light falls away to nothing before the canvas ends, so the stage has no edge
  vec2 c2 = (fc/uRes-.5)*2.;
  rad *= 1.-smoothstep(.60,.98,length(c2*vec2(1.,.92)));
  vec3 col = pow(aces(rad), vec3(1./2.2));
  float lum = max(col.r,max(col.g,col.b));
  col = BG+col*(1.-BG);
  col += (hash21(fc+fract(uT)*61.)-.5)*(1.6/255.)*smoothstep(0.,.02,lum);
  outCol = vec4(col,1.);
}`;
const VERT = `#version 300 es
in vec2 a; void main(){ gl_Position = vec4(a,0.,1.); }`;

const SP = 0.224951, CP = 0.974370, DIST = 9, CH = K.CH, DDEP = K.DDEP, BR = K.BR;
const AT = 0.49, SPAN = 2.7;                 // where the bead sits in its stage, and how much of the world the stage shows
const RO = [0, K.TY + SP*DIST, CP*DIST];
const rnd = (a, b) => a + Math.random()*(b - a);

export function mount() {
  const canvas = document.createElement('canvas'); canvas.className = 'gl'; canvas.setAttribute('aria-hidden', 'true');
  const gl = canvas.getContext('webgl2', { antialias:false, alpha:false, powerPreference:'high-performance' });
  if (!gl) throw new Error('no WebGL 2');
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || 'shader'); return s; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FRAG)); gl.linkProgram(pr);
  if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr) || 'link');
  gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 3,-1, -1,3]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(pr, 'a'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const U = {}; for (const n of ['uRes','uT','uCol','uHot','uLit','uHeat','uGaze','uBlink','uSleep','uSquash','uWob','uPx','uCtr','uSway','uDrop','uSpark']) U[n] = gl.getUniformLocation(pr, n);

  const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  // the bead's life: a few numbers, stepped in time. None of them is read from anything the assistant wrote.
  const S = { t:0, col:LIGHT.grey.slice(), hot:HOT.grey.slice(), name:'', lit:0, litTo:0, heat:1, gaze:[0,0], gazeTo:[0,0], blink:0, blinkT:-1, nextBlink:2.2,
              sleep:0, asleep:false, wave:false, sway:0, sq:0.05, sqV:0, pending:null, nextGlance:3, noBlink:false };
  const drops = [0,1,2].map(() => ({ x:0, y:-9, z:0, r:0, rTo:0, vx:0, vy:0, vz:0, on:false, wait:0 }));
  let sparks = [], sparkAcc = 0, host = null, raf = 0, last = 0, frozen = false, inView = true;
  let scale = Math.min(window.devicePixelRatio || 1, 2), cssW = 0, cssH = 0, pxUnit = 100, slowFrames = 0, fastFrames = 0, frames = 0;
  const fullScale = scale, pointer = { x:0, y:0, at:-99 };
  const beadY = () => CH - DDEP + BR*(1 - S.sq) - 0.010;

  function setColour(name){                       // dim, change, come back: the bead never jumps from one colour to another
    name = LIGHT[name] ? name : '';
    if (name === S.name && !S.pending) return;
    S.name = name;
    S.pending = name ? { col:LIGHT[name].slice(), hot:HOT[name].slice(), lit:1 } : { col:S.col.slice(), hot:S.hot.slice(), lit:0 };
    S.litTo = 0; if (S.blinkT < 0 && !S.noBlink && S.lit > 0.2) S.blinkT = 0;
  }
  function bounce(){
    const liquid = S.lit > 0.6 && !S.asleep;
    S.sqV += liquid ? 2.5 : 0.8;
    if (!liquid || reduce) return;
    drops.forEach((d, i) => { if (d.on || i > 1) return;          // one clear drop and a smaller one beside it
      d.on = true; d.wait = i*0.07; d.r = 0; d.rTo = i ? rnd(0.048, 0.060) : rnd(0.080, 0.094);
      d.x = S.sway + (i ? rnd(-0.16, 0.16) : rnd(-0.05, 0.05)); d.y = beadY() + BR*0.72; d.z = rnd(0.04, 0.14);
      d.vx = i ? rnd(-0.24, 0.24) : rnd(-0.07, 0.07); d.vy = i ? rnd(1.45, 1.8) : rnd(2.0, 2.3); d.vz = rnd(-0.05, 0.12); });
    for (let i = 0; i < 6; i++) spawnSpark(true);
  }
  function spawnSpark(burst){
    if (sparks.length >= 14) return;
    const a = rnd(0, 6.283), r = rnd(0.05, 0.3);
    sparks.push({ x:S.sway + Math.cos(a)*r, y:beadY() + BR*rnd(0.75, 0.95), z:Math.sin(a)*r*0.6 + 0.1,
      vx:rnd(-1, 1)*(burst ? 0.34 : 0.05), vy:burst ? rnd(0.5, 1.15) : rnd(0.26, 0.5), age:0, life:burst ? rnd(0.9, 1.6) : rnd(1.9, 2.9),
      size:rnd(1.1, 2.0), ph:rnd(0, 6.283) });
  }
  function step(dt){
    S.t += dt;
    // light: down fast, up slowly, and the colour changes only in the dark
    const rate = S.litTo > S.lit ? 1.7 : 6.5;
    S.lit += Math.sign(S.litTo - S.lit)*Math.min(Math.abs(S.litTo - S.lit), rate*dt);
    if (S.pending && S.lit <= 0.02){ S.col = S.pending.col; S.hot = S.pending.hot; S.litTo = S.pending.lit; if (S.pending.lit) S.heat = 1.65; S.pending = null; }
    S.heat += ((S.asleep ? 0.55 : 1) - S.heat)*(1 - Math.exp(-dt*2.2));
    S.sleep += ((S.asleep ? 1 : 0) - S.sleep)*(1 - Math.exp(-dt*5));
    if (!S.noBlink){
      if (S.blinkT < 0){ S.nextBlink -= dt; if (S.nextBlink <= 0){ S.blinkT = 0; S.nextBlink = rnd(2.6, 6.2); } }
      else { S.blinkT += dt; const c = 0.085, o = 0.15;
        S.blink = S.blinkT < c ? S.blinkT/c : Math.max(0, 1 - (S.blinkT - c)/o);
        if (S.blinkT > c + o){ S.blinkT = -1; S.blink = 0; } }
    }
    // eyes: follow a finger or a mouse, else mostly look at the person, with the odd glance away
    if (S.t - pointer.at < 2.6){ S.gazeTo = [pointer.x, pointer.y]; }
    else { S.nextGlance -= dt; if (S.nextGlance <= 0){ S.nextGlance = rnd(2.2, 5.5); S.gazeTo = Math.random() < 0.62 ? [0, 0] : [rnd(-0.75, 0.75), rnd(-0.35, 0.5)]; } }
    if (S.asleep) S.gazeTo = [0, -0.25];
    const gk = 1 - Math.exp(-dt*9);
    S.gaze[0] += (S.gazeTo[0] - S.gaze[0])*gk; S.gaze[1] += (S.gazeTo[1] - S.gaze[1])*gk;
    // breath, the spring that answers a touch, and the slow rock that says it would like to talk: the same for every colour
    const rest = 0.05 + (S.asleep ? 0.03 : 0) + (reduce ? 0 : 0.012*Math.sin(S.t*(S.asleep ? 1.05 : 1.75)));
    S.sqV += (-190*(S.sq - rest) - 9*S.sqV)*dt; S.sq += S.sqV*dt;
    S.sq = Math.max(-0.2, Math.min(0.28, S.sq));
    const swayTo = (S.wave && !S.asleep && !reduce) ? 0.055*Math.sin(S.t*1.5) : 0;
    S.sway += (swayTo - S.sway)*(1 - Math.exp(-dt*6));
    const cy = beadY();
    for (const d of drops){ if (!d.on) continue;
      if (d.wait > 0){ d.wait -= dt; continue; }
      d.vy -= 6.6*dt; d.x += d.vx*dt; d.y += d.vy*dt; d.z += d.vz*dt;
      const back = d.vy < 0 && Math.hypot(d.x - S.sway, d.y - cy, d.z) < BR*0.8;
      d.r += ((back ? 0 : d.rTo) - d.r)*(1 - Math.exp(-dt*(back ? 16 : 26)));
      if (back && d.r < 0.004){ d.on = false; d.r = 0; d.y = -9; }
    }
    if (!reduce && S.lit > 0.55 && !S.asleep){ sparkAcc += dt*0.62; while (sparkAcc > 1){ sparkAcc -= 1; spawnSpark(false); } }
    for (const k of sparks){ k.age += dt; k.x += (k.vx + Math.sin(k.age*2.6 + k.ph)*0.05)*dt; k.y += k.vy*dt; k.vy *= 1 - 0.35*dt; k.vx *= 1 - 0.9*dt; }
    sparks = sparks.filter(k => k.age < k.life);
  }
  function project(x, y, z, cx, cy){              // world to canvas pixels, the same camera the shader uses
    const vx = x - RO[0], vy = y - RO[1], vz = z - RO[2];
    const depth = -vy*SP - vz*CP, u = vy*CP - vz*SP;
    return [cx + vx*DIST/depth*pxUnit*scale, cy + u*DIST/depth*pxUnit*scale];
  }
  const dropArr = new Float32Array(12), sparkArr = new Float32Array(56);
  function draw(){
    const w = canvas.width, h = canvas.height, cx = w/2, cy = h*(1 - AT);
    gl.uniform2f(U.uRes, w, h); gl.uniform1f(U.uT, reduce ? 0 : S.t);
    gl.uniform3f(U.uCol, S.col[0], S.col[1], S.col[2]); gl.uniform3f(U.uHot, S.hot[0], S.hot[1], S.hot[2]);
    const l = S.lit*S.lit*(3 - 2*S.lit);
    gl.uniform1f(U.uLit, l); gl.uniform1f(U.uHeat, S.heat*(reduce ? 1 : 1 + 0.055*Math.sin(S.t*1.75)));
    gl.uniform2f(U.uGaze, S.gaze[0], S.gaze[1]); gl.uniform1f(U.uBlink, S.blink); gl.uniform1f(U.uSleep, S.sleep);
    gl.uniform1f(U.uSquash, S.sq); gl.uniform1f(U.uWob, reduce ? 0 : 0.15 + 0.85*l*(1 - S.sleep));
    gl.uniform1f(U.uPx, pxUnit*scale); gl.uniform2f(U.uCtr, cx, cy); gl.uniform1f(U.uSway, S.sway);
    drops.forEach((d, i) => { dropArr[i*4] = d.x; dropArr[i*4+1] = d.y; dropArr[i*4+2] = d.z; dropArr[i*4+3] = d.on && d.wait <= 0 ? d.r : 0; });
    gl.uniform4fv(U.uDrop, dropArr);
    sparkArr.fill(0);
    sparks.forEach((k, i) => { const p = project(k.x, k.y, k.z, cx, cy);
      sparkArr[i*4] = p[0]; sparkArr[i*4+1] = p[1]; sparkArr[i*4+2] = k.size*scale; sparkArr[i*4+3] = Math.pow(Math.sin(Math.PI*k.age/k.life), 0.8)*0.9*l; });
    gl.uniform4fv(U.uSpark, sparkArr);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function resize(){
    if (!host) return;
    const r = host.getBoundingClientRect(); cssW = r.width; cssH = r.height; if (cssW < 2 || cssH < 2) return;
    pxUnit = cssH/SPAN;
    scale = Math.min(scale, Math.sqrt(1.7e6/Math.max(1, cssW*cssH)));          // never more pixels than a phone or a laptop draws easily
    const w = Math.max(2, Math.round(cssW*scale)), h = Math.max(2, Math.round(cssH*scale));
    if (canvas.width !== w || canvas.height !== h){ canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
    if (!raf) draw();
  }
  function frame(now){
    raf = 0; if (frozen || !host || !inView || document.hidden) return;
    const dt = Math.min(0.05, last ? (now - last)/1000 : 0.016); last = now;
    // if the device cannot keep up, draw fewer pixels rather than fewer frames; give them back when it has room again
    if (++frames > 20){ if (dt > 0.026){ slowFrames++; fastFrames = 0; } else { slowFrames = Math.max(0, slowFrames - 1); if (dt < 0.019) fastFrames++; }
      if (slowFrames > 24 && scale > 0.9){ scale = Math.max(0.9, scale*0.82); slowFrames = 0; fastFrames = 0; resize(); }
      else if (fastFrames > 240 && scale < fullScale){ scale = Math.min(fullScale, scale*1.12); fastFrames = 0; resize(); } }
    step(dt); draw(); raf = requestAnimationFrame(frame);
  }
  const run = () => { if (!raf && !frozen && host && inView && !document.hidden){ last = 0; raf = requestAnimationFrame(frame); } };
  const beadOnPage = () => { const r = host.getBoundingClientRect(); return { x:r.left + r.width/2, y:r.top + r.height*AT - 0.03*pxUnit, rad:BR*pxUnit }; };
  const look = e => { if (!host) return; const b = beadOnPage();
    pointer.x = Math.max(-1, Math.min(1, (e.clientX - b.x)/(b.rad*3.4))); pointer.y = Math.max(-1, Math.min(1, (b.y - e.clientY)/(b.rad*3.4))); pointer.at = S.t; };
  window.addEventListener('pointermove', look, { passive:true });
  window.addEventListener('pointerdown', look, { passive:true });
  window.addEventListener('resize', resize);
  document.addEventListener('visibilitychange', run);
  const ro = ('ResizeObserver' in window) ? new ResizeObserver(resize) : null;
  const io = ('IntersectionObserver' in window) ? new IntersectionObserver(es => { inView = es[es.length - 1].isIntersecting; run(); }) : null;

  return {
    canvas,
    attach(el){ if (host === el && canvas.parentNode === el) { resize(); run(); return; }
      if (host){ if (ro) ro.unobserve(host); if (io) io.unobserve(host); }
      host = el; el.insertBefore(canvas, el.firstChild); if (ro) ro.observe(el); if (io) io.observe(el); inView = true; resize(); run(); },
    detach(){ if (host){ if (ro) ro.unobserve(host); if (io) io.unobserve(host); } if (canvas.parentNode) canvas.parentNode.removeChild(canvas); host = null; },
    setColour,
    setState(s){ if ('asleep' in s) S.asleep = !!s.asleep; if ('wave' in s) S.wave = !!s.wave; run(); },
    bounce,
    resize,
    hit(x, y){ if (!host) return false; const b = beadOnPage(); return Math.hypot(x - b.x, y - b.y) < b.rad*1.25; },   // is this point on the bead?
    // Let a bead go whole: off the page, its listeners gone, its context given back. For one made to draw a single picture.
    release(){ frozen = true; if (raf) cancelAnimationFrame(raf); raf = 0; this.detach();
      window.removeEventListener('pointermove', look); window.removeEventListener('pointerdown', look); window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', run); if (ro) ro.disconnect(); if (io) io.disconnect();
      const lose = gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext(); },
    // For checking one frame: stop the clock, run it forward by hand, draw once.
    still(seconds, o){ o = o || {}; frozen = true; if (raf) cancelAnimationFrame(raf); raf = 0;
      S.t = 0; S.lit = 0; S.litTo = 0; S.heat = 1; S.blink = 0; S.blinkT = -1; S.sleep = 0; S.sq = 0.05; S.sqV = 0; S.sway = 0; S.gaze = [0, 0]; S.gazeTo = [0, 0]; S.name = '\u0000'; S.pending = null;
      S.noBlink = !o.blink; S.asleep = !!o.asleep; S.wave = !!o.wave; sparks = []; drops.forEach(d => { d.on = false; d.r = 0; }); pointer.at = -99; S.nextGlance = 1e9;
      if (o.scale) scale = o.scale;
      resize(); setColour(o.colour || '');
      for (let t = 0; t < seconds; t += 1/60){ if (o.gaze){ pointer.x = o.gaze[0]; pointer.y = o.gaze[1]; pointer.at = S.t; }
        if (o.tapAt != null && t <= o.tapAt && t + 1/60 > o.tapAt) bounce(); if (o.shut) S.blink = 1; step(1/60); }
      draw(); return { lit:S.lit, sleep:S.sleep, sparks:sparks.length, w:canvas.width, h:canvas.height }; }
  };
}

// hand the page a maker; the page decides whether to use it (WebGL 2 present, the person's choice)
try {
  const probe = document.createElement('canvas');
  window.CUPEL3D = probe.getContext('webgl2') ? { mount } : null;
} catch (e) { window.CUPEL3D = null; }
window.dispatchEvent(new Event('cupel3d'));
