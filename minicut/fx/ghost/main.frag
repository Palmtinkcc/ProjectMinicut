//#use sampling
//#use blend
uniform int u_n; uniform vec2 u_d; uniform float u_fade; uniform vec3 u_tint;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 acc = texelFetch(u_in, ivec2(xy), 0);
  for (int i = u_n; i >= 1; i--) {
    vec4 lay = bil_clear(xy - u_d * float(i));
    acc = blend_fx(acc, lay.rgb * u_tint, lay.a, 1, pow(u_fade, float(i)));
  }
  o = acc;
}
