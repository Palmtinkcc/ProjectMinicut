//#use sampling
uniform float u_c, u_sp, u_lines, u_mask;
vec4 _crt_base(vec2 xy, out float r2) {
  vec2 n = (xy / u_in_sz - 0.5) * 2.0;
  r2 = dot(n, n);
  float f = 1.0 + u_c * r2;
  vec2 s = (n * f / (1.0 + u_c * 0.5) * 0.5 + 0.5) * u_in_sz;
  vec4 c0 = bil_clear(s);
  float sl = 1.0 - u_lines * (0.5 + 0.5 * cos(6.28318530718 * xy.y / u_sp)) * 0.6;
  float ph = 6.28318530718 * xy.x / u_sp;
  vec3 tri = vec3(cos(ph) * 0.5 + 0.5, cos(ph + 2.094) * 0.5 + 0.5, cos(ph + 4.188) * 0.5 + 0.5);
  vec3 fl = c0.rgb * sl * (1.0 - u_mask * 0.5 + u_mask * 0.5 * tri * 1.6);
  return vec4(fl, c0.a);
}
void main() {
  float r2;
  o = _crt_base(floor(gl_FragCoord.xy), r2);
}
