uniform int u_n; uniform int u_end[80], u_len[80]; uniform vec2 u_in_sz;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 n = ivec2(u_in_sz);
  int L = 0;
  for (int i = 0; i < u_n; i++) {
    if (p.y < u_end[i]) { L = u_len[i]; break; }
  }
  if (L <= 1) {
    o = texelFetch(u_in, p, 0);
    return;
  }
  int left = L / 2;
  int right = L - 1 - left;
  vec4 acc = vec4(0.0);
  for (int k = -left; k <= right; k++) {
    acc += texelFetch(u_in, ivec2(clamp(p.x + k, 0, n.x - 1), p.y), 0);
  }
  o = acc / float(L);
}
