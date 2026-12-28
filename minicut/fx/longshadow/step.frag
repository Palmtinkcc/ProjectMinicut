//#use sampling
uniform vec2 u_sh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float a = texelFetch(u_in, ivec2(xy), 0).r;
  float b = bil_clear(xy - u_sh).r;
  o = vec4(max(a, b), 0.0, 0.0, 1.0);
}
