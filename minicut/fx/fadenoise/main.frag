//#use noise
uniform float u_pr, u_s, u_sw; uniform int u_seed;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  ivec2 cell = ivec2(floor(xy / u_s));
  float n = n_rnd(cell, uint(u_seed));
  float f = n * (1.0 - u_sw) + (xy.x / u_size.x) * u_sw;
  float soft = 0.15;
  float m = clamp((f - (u_pr * (1.0 + soft) - soft)) / soft, 0.0, 1.0);
  o = vec4(c.rgb, c.a * m);
}
