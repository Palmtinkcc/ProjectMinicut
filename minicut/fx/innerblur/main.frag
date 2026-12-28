//#use blend
uniform sampler2D u_blur; uniform float u_b, u_f;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float d = min(min(xy.x, u_size.x - 1.0 - xy.x) / u_size.x, min(xy.y, u_size.y - 1.0 - xy.y) / u_size.y) * 2.0;
  float edge = smoothstep(u_b, u_b + u_f + 1e-3, d);
  vec4 base = texture(u_in, v_uv);
  vec3 bl = texture(u_blur, v_uv).rgb;
  o = blend_fx(base, bl, edge, 2, 1.0);
}
