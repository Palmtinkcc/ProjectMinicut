//#use sampling
uniform int u_n, u_vert; uniform int u_end[61]; uniform float u_sh[61];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int co = u_vert == 1 ? int(xy.x) : int(xy.y);
  float sh = 0.0;
  for (int i = 0; i < u_n; i++) {
    if (co < u_end[i]) { sh = u_sh[i]; break; }
  }
  vec2 s = u_vert == 1
    ? vec2(xy.x, fmodp(xy.y - sh, u_in_sz.y))
    : vec2(fmodp(xy.x - sh, u_in_sz.x), xy.y);
  o = bil(s);
}
