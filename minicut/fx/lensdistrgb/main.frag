//#use sampling
uniform float u_k1, u_sp, u_k2, u_sc;
vec2 _bpos(vec2 n, float r2, float k1, vec2 c, float hh) {
  float f = (1.0 + k1 * r2 + u_k2 * r2 * r2) * u_sc;
  return n * f * hh + c;
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  float hh = u_in_sz.y * 0.5;
  vec2 n = (xy - c) / hh;
  float r2 = dot(n, n);
  float a = texelFetch(u_in, ivec2(xy), 0).a;
  float rr = bil_clear(_bpos(n, r2, u_k1 - u_sp, c, hh)).b;
  float gg = bil_clear(_bpos(n, r2, u_k1, c, hh)).g;
  float bb = bil_clear(_bpos(n, r2, u_k1 + u_sp, c, hh)).r;
  o = vec4(bb, gg, rr, a);
}
