//#use noise
uniform sampler2D u_refl; uniform float u_base, u_s, u_spr; uniform int u_seed;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float n = n_fbm(xy, u_s, uint(u_seed), 0.0, 3);
  float mask = smoothstep(0.62 - u_spr, 0.7 - u_spr + 0.06, n * 0.7 + (xy.y / u_size.y) * 0.6) * (xy.y > u_base ? 1.0 : 0.0);
  vec3 r = texture(u_refl, v_uv).rgb * 0.75 + vec3(64.0, 53.0, 42.0) / 255.0 * 0.15;
  vec3 out_c = mix(c.rgb, r, mask);
  float edge = clamp(1.0 - abs(mask - 0.5) * 2.0, 0.0, 1.0) * 0.15;
  o = vec4(clamp(out_c + edge, 0.0, 1.0), c.a);
}
