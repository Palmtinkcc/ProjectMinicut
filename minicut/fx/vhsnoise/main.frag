//#use noise
uniform float u_a; uniform int u_n, u_seed; uniform int u_y0[5], u_y1[5];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, p, 0);
  uint sd = uint(u_seed);
  vec3 f = c.rgb + (n_rnd(p, sd) - 0.5) * 0.35 * u_a;
  for (int i = 0; i < u_n; i++) {
    if (p.y >= u_y0[i] && p.y < u_y1[i]) {
      f = f * 0.4 + n_rnd(p, sd + uint(i + 1) * 97u) * 0.6 * (0.5 + u_a);
    }
  }
  o = vec4(clamp(f, 0.0, 1.0), c.a);
}
