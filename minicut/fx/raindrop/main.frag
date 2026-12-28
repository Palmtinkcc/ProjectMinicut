//#use sampling
uniform int u_n; uniform float u_rf; uniform float u_px[150], u_py[150], u_rad[150];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 out_c = texelFetch(u_in, ivec2(xy), 0);
  for (int i = 0; i < u_n; i++) {
    float rad = u_rad[i];
    vec2 c = vec2(u_px[i], u_py[i]);
    if (abs(xy.x - c.x) > rad * 1.6 || abs(xy.y - c.y) > rad * 2.2) continue;
    float nx = (xy.x - c.x) / rad;
    float ny = (xy.y - c.y) / (rad * 1.25);
    float r2 = nx * nx + ny * ny;
    if (r2 >= 1.0) continue;
    float z = sqrt(1.0 - r2);
    vec2 s = c - vec2(nx * rad * u_rf, ny * rad * 1.25 * u_rf);
    vec4 win = bil(s);
    float hi = exp(-((nx + 0.35) * (nx + 0.35) + (ny + 0.4) * (ny + 0.4)) / 0.04) * 0.7;
    win.rgb = win.rgb * (0.75 + 0.25 * z) + hi;
    float a = clamp((1.0 - sqrt(r2)) * rad / 1.2, 0.0, 1.0);
    out_c = mix(out_c, win, a);
  }
  o = clamp(out_c, 0.0, 1.0);
}
