uniform sampler2D u_sm; uniform int u_nx, u_ny, u_tw, u_th, u_mir;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float cw = u_size.x / float(u_nx);
  float ch = u_size.y / float(u_ny);
  int i = min(u_nx - 1, int(float(p.x) / cw));
  int j = min(u_ny - 1, int(float(p.y) / ch));
  int x0 = int(float(i) * cw + (cw - float(u_tw)) * 0.5);
  int y0 = int(float(j) * ch + (ch - float(u_th)) * 0.5);
  int lx = p.x - x0;
  int ly = p.y - y0;
  if (lx < 0 || lx >= u_tw || ly < 0 || ly >= u_th) {
    o = vec4(0.0);
    return;
  }
  if (u_mir == 1) {
    if ((i & 1) == 1) lx = u_tw - 1 - lx;
    if ((j & 1) == 1) ly = u_th - 1 - ly;
  }
  o = texelFetch(u_sm, ivec2(lx, ly), 0);
}
