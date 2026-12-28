//#use blend
uniform float u_t, u_op; uniform int u_mode; uniform vec3 u_c1, u_c2; uniform float u_k, u_width, u_mh;
float sm(float x, float a, float b) { float t = clamp((x - a) / max(b - a, 1e-6), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 pat;
  vec2 n = (xy - u_size * 0.5) / u_mh;
  float v = cos(n.x * u_k * 6.0 + u_t) + cos(n.y * u_k * 6.0 - u_t * 0.8) + cos((n.x + n.y) * u_k * 4.0 + u_t * 0.5) + cos(length(n) * u_k * 8.0 - u_t);
  pat = mix(u_c1, u_c2, 1.0 - sm(abs(v), 0.02, 0.02 + u_width / 100.0 * 0.5));
  o = blend_fx(texture(u_in, v_uv), clamp(pat, 0.0, 1.0), 1.0, u_mode, u_op);
}
