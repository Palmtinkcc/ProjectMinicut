//#use sampling
uniform int u_n; uniform int u_end[96]; uniform float u_sh[96];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int y = int(xy.y);
  float sh = 0.0;
  for (int i = 0; i < u_n; i++) {
    if (y < u_end[i]) { sh = u_sh[i]; break; }
  }
  o = bil(vec2(fmodp(xy.x - sh, u_in_sz.x), xy.y));
}
