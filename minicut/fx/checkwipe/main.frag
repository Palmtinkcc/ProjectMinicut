//#use sampling
uniform float u_pr, u_s, u_nx; uniform int u_sweep;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float i = floor(xy.x / u_s);
  float j = floor(xy.y / u_s);
  float off = u_sweep == 1 ? (i / u_nx) : fmodp(i * 0.618 + j * 0.382, 1.0);
  float th = (0.5 * fmodp(i + j, 2.0) + 0.5 * off) * 0.98 + 0.01;
  o = vec4(c.rgb, c.a * (u_pr < th ? 1.0 : 0.0));
}
