uniform sampler2D u_sm; uniform vec2 u_sm_sz;
uniform float u_s, u_r, u_br, u_aa; uniform int u_sq; uniform vec3 u_gap;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float a0 = texelFetch(u_in, ivec2(xy), 0).a;
  vec2 lxy = mod(xy / u_s, 1.0) - 0.5;
  float d = u_sq == 1 ? max(abs(lxy.x), abs(lxy.y)) : length(lxy);
  float m = clamp((u_r - d) * u_aa + 0.5, 0.0, 1.0);
  ivec2 ci = clamp(ivec2(xy / u_s), ivec2(0), ivec2(u_sm_sz) - 1);
  vec3 col = texelFetch(u_sm, ci, 0).rgb * u_br;
  o = vec4(clamp(col * m + u_gap * (1.0 - m), 0.0, 1.0), a0);
}
