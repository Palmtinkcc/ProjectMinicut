//#use blend
uniform sampler2D u_g1, u_g2; uniform vec2 u_c; uniform float u_r0, u_soft, u_op; uniform vec3 u_core; uniform int u_mode;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float core = clamp((u_r0 - length(xy - u_c)) / u_soft + 0.5, 0.0, 1.0);
  vec3 cv = texture(u_g1, v_uv).rgb * 1.5 + texture(u_g2, v_uv).rgb * 1.5 + u_core * (core * 0.9);
  o = blend_fx(base, clamp(cv, 0.0, 1.5), 1.0, u_mode, u_op);
}
