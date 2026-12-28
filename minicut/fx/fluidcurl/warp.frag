//#use sampling
uniform sampler2D u_g, u_mx; uniform float u_amt;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 g = texelFetch(u_g, ivec2(xy), 0);
  vec4 m = texelFetch(u_mx, ivec2(0, 0), 0);
  float norm = max(1e-4, (m.z + m.w) * 0.5);
  vec2 v = vec2(g.y / norm, -g.x / norm);
  o = bil(xy + v * u_amt);
}
