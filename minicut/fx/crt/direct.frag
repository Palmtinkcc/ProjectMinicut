//#use sampling
uniform float u_c, u_sp, u_lines, u_mask, u_bloom, u_vig, u_flick;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 n = (xy / u_in_sz - 0.5) * 2.0;
  float r2 = dot(n, n);
  float f = 1.0 + u_c * r2;
  vec2 s = (n * f / (1.0 + u_c * 0.5) * 0.5 + 0.5) * u_in_sz;
  vec4 c0 = bil_clear(s);
  float sl = 1.0 - u_lines * (0.5 + 0.5 * cos(6.28318530718 * xy.y / u_sp)) * 0.6;
  float ph = 6.28318530718 * xy.x / u_sp;
  vec3 tri = vec3(cos(ph) * 0.5 + 0.5, cos(ph + 2.094) * 0.5 + 0.5, cos(ph + 4.188) * 0.5 + 0.5);
  vec3 fl = c0.rgb * sl * (1.0 - u_mask * 0.5 + u_mask * 0.5 * tri * 1.6);
  float v = 1.0 - clamp(r2 - 0.5, 0.0, 1.0) * u_vig;
  fl = fl * v * u_flick;
  o = vec4(clamp(fl, 0.0, 1.0), c0.a);
}
