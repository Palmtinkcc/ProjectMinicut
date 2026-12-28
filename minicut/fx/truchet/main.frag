//#use blend
uniform float u_t, u_op; uniform int u_mode; uniform vec3 u_c1, u_c2; uniform float u_s, u_thick; uniform int u_fill, u_seed;
float sm(float x, float a, float b) { float t = clamp((x - a) / max(b - a, 1e-6), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 pat;
  float u = xy.x / u_s + u_t * 0.2, v = xy.y / u_s;
  int i = int(floor(u)), j = int(floor(v));
  float fx = u - floor(u), fy = v - floor(v);
  int bit = (i ^ j ^ u_seed) & 1;
  float d1 = bit == 0 ? length(vec2(fx, fy)) : length(vec2(1.0 - fx, fy));
  float d2 = bit == 0 ? length(vec2(1.0 - fx, 1.0 - fy)) : length(vec2(fx, 1.0 - fy));
  float d = min(abs(d1 - 0.5), abs(d2 - 0.5));
  float m = 1.0 - sm(d, u_thick / 200.0 - 0.02, u_thick / 200.0 + 0.02);
  if (u_fill == 1) m = ((min(d1, d2) < 0.5) != (((i + j) & 1) == 1)) ? 1.0 : 0.0;
  pat = mix(u_c1, u_c2, m);
  o = blend_fx(texture(u_in, v_uv), clamp(pat, 0.0, 1.0), 1.0, u_mode, u_op);
}
