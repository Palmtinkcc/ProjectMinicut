//#use noise
//#use blend
uniform float u_s, u_t, u_ew; uniform int u_seed;
vec3 _ember(float v) {
  vec3 c0 = vec3(0.0, 5.0, 26.0) / 255.0;
  vec3 c1 = vec3(0.0, 42.0, 255.0) / 255.0;
  vec3 c2 = vec3(0.0, 154.0, 255.0) / 255.0;
  vec3 c3 = vec3(168.0, 241.0, 255.0) / 255.0;
  if (v < 0.4) return mix(c0, c1, v / 0.4);
  if (v < 0.75) return mix(c1, c2, (v - 0.4) / 0.35);
  return mix(c2, c3, (v - 0.75) / 0.25);
}
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float n = n_fbm(xy, u_s, uint(u_seed), 0.0, 5);
  float f = n * 0.55 + (1.0 - xy.y / u_size.y) * 0.45;
  bool burnt = f < u_t;
  float edge = clamp(1.0 - abs(f - u_t) / u_ew, 0.0, 1.0);
  vec4 out_c = vec4(c.rgb, c.a * (burnt ? 0.0 : 1.0));
  bool inside = (edge > 0.0) && (!burnt || edge > 0.5);
  vec3 lay = inside ? _ember(edge) : vec3(0.0);
  o = blend_fx(out_c, lay, clamp(edge * 1.3, 0.0, 1.0) * c.a, 0, 1.0);
}
