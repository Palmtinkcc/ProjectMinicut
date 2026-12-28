//#use sampling
uniform float u_sh[512];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float sh = u_sh[int(xy.y)];
  o = bil(vec2(fmodp(xy.x - sh, u_in_sz.x), xy.y));
}
