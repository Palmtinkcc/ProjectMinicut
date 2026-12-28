uniform ivec4 u_box; uniform ivec2 u_sm;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  if (p.x < u_box.x || p.x >= u_box.z || p.y < u_box.y || p.y >= u_box.w) {
    o = texelFetch(u_in, p, 0);
    return;
  }
  ivec2 bsz = u_box.zw - u_box.xy;
  ivec2 lp = p - u_box.xy;
  ivec2 cell = clamp(ivec2(floor(vec2(lp) * vec2(u_sm) / vec2(bsz))), ivec2(0), u_sm - 1);
  vec2 c0 = floor(vec2(cell) * vec2(bsz) / vec2(u_sm));
  vec2 c1 = max(c0 + 1.0, floor(vec2(cell + 1) * vec2(bsz) / vec2(u_sm)));
  int nx = clamp(int(c1.x - c0.x), 1, 8);
  int ny = clamp(int(c1.y - c0.y), 1, 8);
  vec4 acc = vec4(0.0);
  for (int j = 0; j < ny; j++) {
    int sy = u_box.y + int(floor(mix(c0.y, c1.y, (float(j) + 0.5) / float(ny))));
    for (int i = 0; i < nx; i++) {
      int sx = u_box.x + int(floor(mix(c0.x, c1.x, (float(i) + 0.5) / float(nx))));
      acc += texelFetch(u_in, ivec2(sx, sy), 0);
    }
  }
  o = acc / float(nx * ny);
}
