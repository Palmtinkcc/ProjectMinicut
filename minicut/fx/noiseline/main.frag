//#use noise
uniform int u_n, u_tint, u_seed; uniform vec3 u_col;
uniform int u_x0[62], u_y0[62], u_x1[62], u_y1[62];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, p, 0);
  vec3 rgb = c.rgb;
  uint sd = uint(u_seed);
  for (int i = 0; i < u_n; i++) {
    if (p.x >= u_x0[i] && p.x < u_x1[i] && p.y >= u_y0[i] && p.y < u_y1[i]) {
      float nz = n_rnd(p, sd + uint(i) * 71u);
      rgb = u_tint == 1 ? (nz * 0.5 + u_col * 0.5) : vec3(nz);
    }
  }
  o = vec4(rgb, c.a);
}
