uniform int u_n;
uniform vec2 u_cols[16];

void main() {
  ivec2 ip = ivec2(gl_FragCoord.xy);
  ivec2 n = ivec2(textureSize(u_in, 0));
  int sx = ip.x;
  for (int i = 0; i < u_n; i++) {
    if (float(ip.x) >= u_cols[i].x && float(ip.x) < u_cols[i].y) {
      sx = int(u_cols[i].x);
    }
  }
  o = texelFetch(u_in, clamp(ivec2(sx, ip.y), ivec2(0), n - 1), 0);
}
