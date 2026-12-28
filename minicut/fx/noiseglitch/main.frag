//#use noise
uniform float u_k; uniform int u_mono, u_n, u_seed;
uniform int u_x0[11], u_y0[11], u_x1[11], u_y1[11];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, p, 0);
  vec3 rgb = c.rgb;
  uint sd = uint(u_seed);
  for (int i = 0; i < u_n; i++) {
    if (p.x >= u_x0[i] && p.x < u_x1[i] && p.y >= u_y0[i] && p.y < u_y1[i]) {
      uint s = sd + uint(i) * 131u;
      vec3 nz = u_mono == 1
        ? vec3(n_rnd(p, s))
        : vec3(n_rnd(p, s), n_rnd(p, s + 1u), n_rnd(p, s + 2u));
      rgb = mix(rgb, nz, u_k);
    }
  }
  o = vec4(rgb, c.a);
}
