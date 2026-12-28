uniform vec3 u_sh, u_mid, u_hi; uniform float u_a;
void main() {
  vec4 c = texture(u_in, v_uv);
  float g = lum(c.rgb);
  vec3 m = g < 0.5 ? mix(u_sh, u_mid, g * 2.0) : mix(u_mid, u_hi, (g - 0.5) * 2.0);
  o = vec4(mix(c.rgb, m, u_a), c.a);
}
