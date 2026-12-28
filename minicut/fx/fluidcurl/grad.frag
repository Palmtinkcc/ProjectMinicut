//#use noise
uniform float u_s, u_t; uniform int u_seed;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float px1 = n_fbm(vec2(min(xy.x + 1.0, u_size.x - 1.0), xy.y), u_s, sd, u_t, 4);
  float px0 = n_fbm(vec2(max(xy.x - 1.0, 0.0), xy.y), u_s, sd, u_t, 4);
  float py1 = n_fbm(vec2(xy.x, min(xy.y + 1.0, u_size.y - 1.0)), u_s, sd, u_t, 4);
  float py0 = n_fbm(vec2(xy.x, max(xy.y - 1.0, 0.0)), u_s, sd, u_t, 4);
  float gx = (xy.x > 0.0 && xy.x < u_size.x - 1.0) ? (px1 - px0) * 0.5 : (px1 - px0);
  float gy = (xy.y > 0.0 && xy.y < u_size.y - 1.0) ? (py1 - py0) * 0.5 : (py1 - py0);
  o = vec4(gx, gy, abs(gx), abs(gy));
}
