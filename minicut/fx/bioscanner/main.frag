//#use sampling
uniform vec3 u_col; uniform float u_pos, u_bw, u_gs;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float L = lum(c.rgb);
  float y = xy.y / u_size.y;
  float beam = pow(clamp(1.0 - abs(y - u_pos) / u_bw, 0.0, 1.0), 2.0);
  float gx = abs(fmodp(xy.x, u_gs) - u_gs * 0.5);
  float gy = abs(fmodp(xy.y, u_gs) - u_gs * 0.5);
  float grid = (gx < 0.6 || gy < 0.6) ? 1.0 : 0.0;
  float wire = clamp(1.0 - gy / 1.2, 0.0, 1.0) * clamp(L * 1.5, 0.0, 1.0);
  vec3 body = c.rgb * (0.55 + 0.45 * (1.0 - beam)) * 0.8;
  vec3 scan = wire * u_col * 1.3 + grid * u_col * 0.4 + c.rgb * 0.25;
  vec3 out_c = mix(body, scan, beam) + u_col * 0.06 + (beam > 0.9 ? u_col * 0.4 : vec3(0.0));
  o = vec4(clamp(out_c, 0.0, 1.0), c.a);
}
