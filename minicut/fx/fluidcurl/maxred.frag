uniform vec2 u_in_sz;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy) * 4;
  ivec2 n = ivec2(u_in_sz);
  float mx = 0.0, my = 0.0;
  for (int j = 0; j < 4; j++) {
    int y = p.y + j;
    if (y >= n.y) break;
    for (int i = 0; i < 4; i++) {
      int x = p.x + i;
      if (x >= n.x) break;
      vec4 v = texelFetch(u_in, ivec2(x, y), 0);
      mx = max(mx, v.z);
      my = max(my, v.w);
    }
  }
  o = vec4(0.0, 0.0, mx, my);
}
