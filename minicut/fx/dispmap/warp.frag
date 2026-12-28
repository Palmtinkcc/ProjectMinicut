//#use sampling
uniform sampler2D u_map; uniform vec2 u_dir;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float m = texture(u_map, v_uv).r;
  o = bil(xy + u_dir * (m - 0.5));
}
