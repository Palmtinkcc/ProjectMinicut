//#use noise
//#use blend
uniform vec2 u_dir; uniform float u_ext, u_pos, u_wob, u_s70, u_s40, u_s10, u_lt; uniform int u_seed;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float d = dot(xy - u_size * 0.5, u_dir);
  float wob = (n_fbm(xy, u_s70, uint(u_seed), u_lt * 0.8, 3) - 0.5) * u_ext * u_wob
            + sin(xy.y / u_s40 + u_lt * 3.0) * u_ext * 0.01;
  float m = smoothstep(u_pos - 1.5, u_pos + 1.5, d + wob);
  float rim = pow(clamp(1.0 - abs(d + wob - u_pos) / u_s10, 0.0, 1.0), 2.0);
  vec4 out_c = vec4(c.rgb, c.a * m);
  o = blend_fx(out_c, vec3(1.0), rim * 0.6 * m, 3, 1.0);
}
