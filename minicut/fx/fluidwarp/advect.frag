//#use sampling
uniform sampler2D u_v; uniform vec2 u_v_sz; uniform int u_steps; uniform float u_st;
vec4 _fv(ivec2 i) { ivec2 n = ivec2(u_v_sz); return texelFetch(u_v, ivec2(rfl(i.x, n.x), rfl(i.y, n.y)), 0); }
vec2 _bilv(vec2 s) {
  vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
  return mix(mix(_fv(i).xy, _fv(i + ivec2(1, 0)).xy, t.x),
             mix(_fv(i + ivec2(0, 1)).xy, _fv(i + ivec2(1, 1)).xy, t.x), t.y);
}
void main() {
  vec2 p = floor(gl_FragCoord.xy);
  for (int i = 0; i < u_steps; i++) {
    p += _bilv(p) * u_st;
  }
  o = bil(p);
}
