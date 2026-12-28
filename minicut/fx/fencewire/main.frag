//#use blend
uniform float u_t, u_op; uniform int u_mode; uniform vec3 u_c1, u_c2; uniform float u_s, u_thick;
float sm(float x, float a, float b) { float t = clamp((x - a) / max(b - a, 1e-6), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 pat;
  float u = (xy.x + xy.y) / u_s + u_t * 0.3, v = (xy.x - xy.y) / u_s;
  float d = min(abs(sin(3.14159265358979 * u)), abs(sin(3.14159265358979 * v)));
  float wire = 1.0 - sm(d, 0.03, 0.03 + u_thick / 100.0 * 0.4);
  float shade = 0.6 + 0.4 * cos(3.14159265358979 * u) * cos(3.14159265358979 * v);
  pat = u_c1 * (1.0 - wire) + u_c2 * wire * shade;
  o = blend_fx(texture(u_in, v_uv), clamp(pat, 0.0, 1.0), 1.0, u_mode, u_op);
}
