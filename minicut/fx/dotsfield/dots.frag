uniform float u_s, u_sz, u_t; uniform int u_rn, u_nx, u_ny; uniform vec3 u_col;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int i0 = int(round(xy.x / u_s));
  int j0 = int(round(xy.y / u_s));
  int jmin = max(0, j0 - u_rn), jmax = min(u_ny - 1, j0 + u_rn);
  int imin = max(0, i0 - u_rn), imax = min(u_nx - 1, i0 + u_rn);
  vec3 cv = vec3(0.0);
  for (int j = jmin; j <= jmax; j++) {
    for (int i = imin; i <= imax; i++) {
      float ph = sin(float(i) * 1.7 + float(j) * 2.3) * 6.28;
      float k = 0.5 + 0.5 * sin(u_t * 2.0 + ph);
      float cx = floor(float(i) * u_s + sin(u_t + ph) * u_s * 0.3);
      float cy = floor(float(j) * u_s + cos(u_t * 0.8 + ph) * u_s * 0.3);
      float rad = float(max(1, int(u_sz * (0.4 + k * 0.8))));
      float d = length(xy - vec2(cx, cy));
      float aa = clamp(rad + 0.5 - d, 0.0, 1.0);
      cv = mix(cv, u_col * k, aa);
    }
  }
  o = vec4(cv, 1.0);
}
