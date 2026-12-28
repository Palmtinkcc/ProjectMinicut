//#use sampling
uniform int u_n; uniform int u_x0[17], u_y0[17], u_x1[17], u_y1[17], u_k[17], u_dx[17];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sz = ivec2(u_in_sz);
  vec4 cur = texelFetch(u_in, p, 0);
  for (int i = 0; i < u_n; i++) {
    if (p.x >= u_x0[i] && p.x < u_x1[i] && p.y >= u_y0[i] && p.y < u_y1[i]) {
      int k = u_k[i];
      if (k == 0) {
        cur = texelFetch(u_in, ivec2(pmod(p.x - u_dx[i], sz.x), p.y), 0);
      } else if (k == 1) {
        cur.rgb = 1.0 - cur.rgb;
      } else if (k == 2) {
        cur.rgb = cur.brg;
      } else {
        cur.b = texelFetch(u_in, ivec2(pmod(p.x - u_dx[i], sz.x), p.y), 0).b;
      }
    }
  }
  o = cur;
}
