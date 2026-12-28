//#use sampling
//#use noise
//#use blend
uniform float u_s, u_t, u_bands, u_hue, u_wp, u_op; uniform int u_seed, u_mode;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float f = n_fbm(xy, u_s, uint(u_seed), u_t * 0.5, 3);
  float d = (f - 0.5) * u_wp;
  vec4 base = bil(xy + vec2(d, d * 0.7));
  float band = fract(f * u_bands + u_t * 0.3);
  vec3 col = hsv2bgr(vec3(band * 0.9 + u_hue, 0.85, 1.0));
  float m = clamp(0.5 + 0.5 * sin(f * 9.0 + u_t), 0.0, 1.0);
  o = blend_fx(base, col, m, u_mode, u_op);
}
