//#use sampling
uniform vec2 u_sh; uniform float u_w;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 a = texelFetch(u_in, ivec2(xy), 0).rgb;
  vec3 b = bil_rep(xy - u_sh).rgb * u_w;
  o = vec4(max(a, b), 1.0);
}
