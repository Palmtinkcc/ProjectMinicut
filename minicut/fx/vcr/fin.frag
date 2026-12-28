//#use sampling
//#use noise
uniform float u_a; uniform int u_y0, u_rb, u_seed;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sz = ivec2(u_in_sz);
  vec4 c = texelFetch(u_in, p, 0);
  float b = texelFetch(u_in, ivec2(pmod(p.x + u_rb, sz.x), p.y), 0).r;
  float r = texelFetch(u_in, ivec2(pmod(p.x - u_rb, sz.x), p.y), 0).b;
  vec3 rgb = vec3(b, c.g, r);
  if (p.y >= u_y0) {
    float nz = n_rnd(p, uint(u_seed)) * u_a * 0.7;
    rgb = clamp(rgb * 0.5 + nz, 0.0, 1.0);
  }
  o = vec4(rgb, c.a);
}
