//#use sampling
uniform int u_nb, u_nr; uniform int u_eb[96], u_er[96]; uniform float u_sb[96], u_sr[96];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int y = int(xy.y);
  float sb = 0.0, sr = 0.0;
  for (int i = 0; i < u_nb; i++) {
    if (y < u_eb[i]) { sb = u_sb[i]; break; }
  }
  for (int i = 0; i < u_nr; i++) {
    if (y < u_er[i]) { sr = u_sr[i]; break; }
  }
  vec4 c = texelFetch(u_in, ivec2(xy), 0);
  float bb = bil(vec2(fmodp(xy.x - sb, u_in_sz.x), xy.y)).r;
  float rr = bil(vec2(fmodp(xy.x - sr, u_in_sz.x), xy.y)).b;
  o = vec4(bb, c.g, rr, c.a);
}
