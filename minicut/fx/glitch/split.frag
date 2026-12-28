//#use sampling
uniform float u_d;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, ivec2(xy), 0);
  float rr = bil_rep(vec2(xy.x - u_d, xy.y)).b;
  float bb = bil_rep(vec2(xy.x + u_d, xy.y)).r;
  o = vec4(bb, c.g, rr, c.a);
}
