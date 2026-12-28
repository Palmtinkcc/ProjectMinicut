//#use noise
uniform float u_a; uniform int u_n, u_seed;
uniform int u_x0[42], u_y0[42], u_x1[42], u_y1[42]; uniform float u_v[42];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, p, 0);
  vec3 rgb = c.rgb;
  for (int i = 0; i < u_n; i++) {
    if (p.x >= u_x0[i] && p.x < u_x1[i] && p.y >= u_y0[i] && p.y < u_y1[i]) {
      rgb = rgb * 0.3 + vec3(u_v[i]) * 0.7;
    }
  }
  if (n_rnd(p, uint(u_seed)) < u_a * 0.01) rgb = vec3(0.0);
  o = vec4(clamp(rgb, 0.0, 1.0), c.a);
}
