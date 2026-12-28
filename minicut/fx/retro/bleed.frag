//#use sampling
uniform sampler2D u_rb; uniform vec2 u_rb_sz; uniform int u_sh;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sz = ivec2(u_rb_sz);
  vec4 c = texelFetch(u_in, p, 0);
  float rr = texelFetch(u_rb, ivec2(pmod(p.x - u_sh, sz.x), p.y), 0).b;
  o = vec4(c.r, c.g, rr, c.a);
}
