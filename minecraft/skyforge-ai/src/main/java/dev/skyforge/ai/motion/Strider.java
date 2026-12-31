package dev.skyforge.ai.motion;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.ai.gear.Stance;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.gfx.Gfx;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Two to eight arms out of the back. The upper two hang over the shoulders like a mantis, the lower ones walk, with six there is a pair between.
 * Each finds its own elbow, each goes its own way when idle, and all of them fold into the pack between the shoulder blades.
 */
public final class Strider {
   private static final int STRIKE = 11, STEP = 5;
   private static final float UPPER = 0.62F, FORE = 0.74F;
   private static final Map<Integer, Strider> ALL = new HashMap<>();

   /** The menu shows them whether they are out or not. */
   public static boolean shown;

   private float out, outOld, ground = 1, groundOld = 1, fly, flyOld;
   private int count;
   /** How much of each job (FlightStyle.Limb) shows, so they glide from one to the next. */
   private final float[] job = {1, 0, 0, 0}, jobOld = {1, 0, 0, 0};
   private Vec3 aim, aimOld;
   private final int[] strike = new int[8], foe = new int[8], step = new int[4];
   private final Vec3[] foot = new Vec3[4], left = new Vec3[4], last = new Vec3[8];

   private Strider() {
   }

   static void clear() {
      ALL.clear();
      Mech.forget();
   }

   public static void strike(JsonObject o) {
      Strider s = ALL.get(o.get("who").getAsInt());
      if (s != null) {
         int arm = o.get("arm").getAsInt() & 7;
         s.strike[arm] = STRIKE;
         s.foe[arm] = o.get("at").getAsInt();
         s.last[arm] = null;
      }
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         Strider s = ALL.get(p.getId());
         if (s == null) {
            if (!on(p)) {
               continue;
            }
            ALL.put(p.getId(), s = new Strider());
         }
         s.move(p);
         if (s.out == 0 && !on(p)) {
            ALL.remove(p.getId());
         }
      }
   }

   private static boolean on(Player p) {
      return Stance.arms(p) || shown && p == Minecraft.getInstance().player;
   }

   /** What the arm is: 0 hangs over a shoulder, 1 reaches past the ribs, 2 walks in front, 3 walks behind. */
   private static int role(int i, int count) {
      return i < 2 ? 0 : count == 4 ? 2 : i / 2;
   }

   private void look(Player p) {
      flyOld = fly;
      var pose = ClientState.POSES.get(p.getId());
      fly += ((pose != null && pose.flying() ? 1 : 0) - fly) * 0.2F;
      int now = FlightStyle.limb(p).ordinal();
      for (int i = 0; i < 4; i++) {
         jobOld[i] = job[i];
         job[i] += ((i == now ? 1 : 0) - job[i]) * 0.18F;
      }
      Vec3 to = p.getEyePosition().add(p.getViewVector(1).scale(4));
      if (now == FlightStyle.Limb.BUILD.ordinal() && p == Minecraft.getInstance().player && Minecraft.getInstance().hitResult instanceof net.minecraft.world.phys.BlockHitResult h && h.getType() != HitResult.Type.MISS) {
         to = h.getLocation();
      } else if (now == FlightStyle.Limb.FIGHT.ordinal()) {
         double near = 81;
         for (Entity e : p.level().getEntities(p, p.getBoundingBox().inflate(9), e -> e instanceof net.minecraft.world.entity.monster.Enemy && e.isAlive())) {
            if (e.distanceToSqr(p) < near) {
               near = e.distanceToSqr(p);
               to = e.getBoundingBox().getCenter();
            }
         }
      }
      aimOld = aim == null || aim.distanceToSqr(to) > 400 ? to : aim;
      aim = aimOld.lerp(to, 0.35);
   }

   private void move(Player p) {
      int want = FlightStyle.arms(p);
      if (out == 0) {
         count = want;                              // another number: they fold away, and that many come out
      }
      look(p);
      outOld = out;
      groundOld = ground;
      out = Mth.clamp(out + (on(p) && want == count ? 0.055F : -0.075F), 0, 1);
      ground += ((p.onGround() ? 1 : 0) - ground) * 0.3F;
      for (int i = 0; i < 8; i++) {
         if (strike[i] > 0) {
            strike[i]--;
            Entity e = p.level().getEntity(foe[i]);
            if (e != null) {
               last[i] = e.getBoundingBox().getCenter();
            }
         }
      }
      // the lower ones take turns, crosswise: each stays where it stands until the body has left it behind
      Vec3 going = new Vec3(p.getX() - p.xo, 0, p.getZ() - p.zo).scale(5);
      if (going.lengthSqr() > 0.5) {
         going = going.normalize().scale(0.7);
      }
      for (int i = 0; i < 4; i++) {
         step[i] = Math.max(0, step[i] - 1);
         float yaw = p.yBodyRot * Mth.DEG_TO_RAD, side = i % 2 == 0 ? -1 : 1, wide = i > 1 ? 0.7F : count == 8 ? 1.02F : 0.82F, behind = i > 1 ? 0.95F : count == 8 ? 0.12F : 0.42F;
         int other = i == 0 || i == 3 ? 1 : 0;
         Vec3 home = p.position().add(new Vec3(Mth.cos(yaw) * side * wide + Mth.sin(yaw) * behind, 0, Mth.sin(yaw) * side * wide - Mth.cos(yaw) * behind).scale(p.getScale())).add(going);
         if (foot[i] == null || foot[i].distanceToSqr(p.position()) > 16) {
            foot[i] = left[i] = home;
         }
         if (p.onGround() && step[i] == 0 && Math.max(step[other], step[3 - other]) < 2 && foot[i].subtract(home).horizontalDistance() > 0.34) {
            var hit = p.level().clip(new ClipContext(home.add(0, 0.9, 0), home.add(0, -0.9, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
            left[i] = foot[i];
            foot[i] = hit.getType() == HitResult.Type.MISS ? home : hit.getLocation();
            step[i] = STEP;
         }
      }
   }

   private static float ease(float k) {
      k = Mth.clamp(k, 0, 1);
      return k * k * (3 - 2 * k);
   }

   private static Vector3f mix(Vector3f a, Vector3f b, float k) {
      return new Vector3f(a).lerp(b, k);
   }

   /** {@code pose} stands in the wearer's model space; it also tells where in there a place in the world is. */
   static void draw(PoseStack pose, MultiBufferSource buffers, int light, Player p, HumanoidModel<?> body, float partial, float age) {
      Strider s = ALL.get(p.getId());
      float out = s == null ? 0 : Mth.lerp(partial, s.outOld, s.out);
      if (out <= 0) {
         return;
      }
      Mech.Paint paint = Mech.paint(p);
      Matrix4f in = Gfx.inLevel() ? new Matrix4f(pose.last().pose()).invert() : null;
      Vec3 cam = Minecraft.getInstance().gameRenderer.getMainCamera().getPosition();
      PoseStack back = new PoseStack();
      body.body.translateAndRotate(back);
      Matrix4f at = back.last().pose();
      Vector3f[] root = new Vector3f[s.count], tip = new Vector3f[s.count], pole = new Vector3f[s.count];
      float[] grip = new float[s.count];
      float ground = Mth.lerp(partial, s.groundOld, s.ground), fly = Mth.lerp(partial, s.flyOld, s.fly);
      Vector3f ahead = in == null || s.aim == null ? new Vector3f(0, 0.1F, -3) : in.transformPosition(s.aimOld.lerp(s.aim, partial).subtract(cam).toVector3f());
      for (int i = 0; i < s.count; i++) {
         int role = role(i, s.count);
         boolean upper = role < 2;
         float side = i % 2 == 0 ? -1 : 1, own = age * (0.05F + i * 0.007F) + i * 1.9F;
         float arm = ease(out * 1.7F - 0.35F - i * 0.4F / s.count);
         root[i] = at.transformPosition(new Vector3f(side * 0.15F, 0.13F + (role == 0 ? 0 : s.count == 4 ? 0.23F : role * 0.11F), 0.29F));
         Vector3f folded = at.transformPosition(new Vector3f(side * 0.1F, upper ? 0.62F : 0.05F, 0.36F));
         Vector3f rest;
         if (upper) {
            rest = new Vector3f(side * (0.72F + Mth.sin(own) * 0.07F), -0.62F + Mth.sin(own * 1.3F) * 0.07F, -0.34F + Mth.cos(own * 0.8F) * 0.09F);
            if (role == 1) {
               rest = new Vector3f(side * (0.98F + Mth.sin(own) * 0.06F), 0.3F + Mth.sin(own * 1.3F) * 0.08F, -0.2F + Mth.cos(own * 0.8F) * 0.08F);
            }
            rest = s.busy(rest, root[i], ahead, i, role, side, own, age, partial);
         } else {
            int leg = i - (s.count - (s.count == 8 ? 4 : 2));
            // in the air they trail; on the ground they stand
            rest = new Vector3f(side * (0.46F + Mth.sin(own) * 0.05F), 1.02F + Mth.sin(own * 1.2F) * 0.06F, 0.66F);
            if (ground > 0.02F && in != null && s.foot[leg] != null) {
               float k = 1 - (s.step[leg] - partial) / STEP;
               k = s.step[leg] == 0 ? 1 : ease(k);
               Vec3 w = s.left[leg].lerp(s.foot[leg], k).add(0, Mth.sin(k * Mth.PI) * 0.28, 0).subtract(cam);
               Vector3f stand = in.transformPosition(w.toVector3f());
               if (stand.lengthSquared() < 9) {
                  rest = mix(rest, stand, ease(ground));
               }
            } else if (in == null) {
               rest.set(side * (role == 3 ? 0.7F : 0.9F), 1.48F, role == 3 ? 0.9F : 0.3F);
            }
         }
         if (fly > 0.02F) {                         // drawn in behind the body, out of the wind
            Vector3f trail = at.transformPosition(new Vector3f(side * (0.2F + 0.1F * role + Mth.sin(own) * 0.03F), 0.86F + 0.14F * role + Mth.sin(own * 1.4F) * 0.04F, 0.62F - 0.06F * role));
            rest = mix(rest, trail, fly * (upper ? 1 - 0.7F * Mth.lerp(partial, s.jobOld[1], s.job[1]) : 1));
         }
         tip[i] = mix(folded, rest, arm);
         grip[i] = 0.35F + 0.2F * Mth.sin(own * 0.7F);
         if (s.strike[i] > 0 && s.last[i] != null && in != null) {
            float k = 1 - (s.strike[i] - partial) / STRIKE, reach = k < 0.22F ? -0.35F * ease(k / 0.22F) : k < 0.45F ? Mth.lerp(ease((k - 0.22F) / 0.23F), -0.35F, 1) : 1 - ease((k - 0.45F) / 0.55F);
            Vector3f hit = in.transformPosition(s.last[i].subtract(cam).toVector3f());
            if (hit.lengthSquared() < 36) {
               tip[i] = mix(tip[i], hit, reach);
            }
            grip[i] = k < 0.4F ? 1 : 0.05F;
         }
         pole[i] = new Vector3f(side * 0.75F, upper ? -0.9F : -0.75F, upper ? 0.7F : 0.9F);
      }
      for (int round = 0; round < 2; round++) {
         Mech m = new Mech(pose, buffers, light, round == 1);
         float pulse = 0.75F + 0.25F * Mth.sin(age * 0.18F);
         // the pack they live in: two lids that slide apart, a drum that turns
         float lid = ease(out * 3);
         pose.pushPose();
         body.body.translateAndRotate(pose);
         m.box(-3.2F, 0.8F, 2.6F, 3.2F, 7.4F, 4.6F * lid + 2.7F * (1 - lid), 0.9F, Mech.DARK);
         for (int side = -1; side <= 1; side += 2) {
            float x = side * (1.1F + lid * 1.2F);
            m.box(x - 1.1F, 0.4F, 3.6F + lid, x + 1.1F, 7.8F, 4.4F + lid, 0.86F, paint.main());
         }
         pose.translate(0, 4.1F / 16, 4.9F / 16);
         pose.mulPose(Axis.ZP.rotation(age * 0.06F * lid));
         m.box(-1.2F, -1.2F, -0.4F, 1.2F, 1.2F, 0.5F * lid, 1, Mech.STEEL);
         m.lamp(-0.6F, -0.6F, 0.4F, 0.6F, 0.6F, 0.7F, paint.glow(), lid * pulse);
         pose.popPose();
         for (int i = 0; i < s.count; i++) {
            limb(m, root[i], tip[i], pole[i], paint, grip[i], pulse);
         }
      }
   }

   /** Where an arm that isn't walking holds its hand while it has something to do. */
   private Vector3f busy(Vector3f rest, Vector3f root, Vector3f ahead, int i, int role, float side, float own, float age, float partial) {
      float fight = Mth.lerp(partial, jobOld[1], job[1]), guard = Mth.lerp(partial, jobOld[2], job[2]), build = Mth.lerp(partial, jobOld[3], job[3]);
      Vector3f way = new Vector3f(ahead).sub(root);
      float far = way.length();
      way.div(Math.max(0.01F, far));
      if (fight > 0.01F) {                          // drawn back like a snake, pointing at whoever is nearest
         Vector3f p = new Vector3f(side * (role == 0 ? 0.62F : 1.0F), role == 0 ? -0.86F : 0.02F, -0.12F).add(new Vector3f(way).mul(0.46F + 0.07F * Mth.sin(own * 2.4F)));
         rest = mix(rest, p, fight);
      }
      if (guard > 0.01F) {                          // crossed in front, slowly circling
         float turn = age * 0.05F + i * 1.7F;
         rest = mix(rest, new Vector3f(side * (role == 0 ? 0.3F : 0.66F) + Mth.cos(turn) * 0.05F, (role == 0 ? -0.02F : 0.52F) + Mth.sin(turn) * 0.06F, -0.86F), guard);
      }
      if (build > 0.01F) {                          // hands on the job, one after the other
         float reach = Math.min(far, 1.12F) - 0.1F - 0.13F * Math.max(0, Mth.sin(age * 0.34F + i * 1.9F));
         Vector3f p = new Vector3f(root).add(new Vector3f(way).mul(reach)).add(side * (role == 0 ? 0.2F : 0.34F), role == 0 ? -0.22F : 0.14F, 0);
         rest = mix(rest, p, build);
      }
      return rest;
   }

   private static void limb(Mech m, Vector3f root, Vector3f tip, Vector3f pole, Mech.Paint paint, float grip, float pulse) {
      Vector3f way = new Vector3f(tip).sub(root);
      float d = way.length(), most = UPPER + FORE - 0.02F;
      if (d > most) {
         tip = new Vector3f(root).add(way.mul(most / d));
         d = most;
      }
      d = Math.max(d, Math.abs(FORE - UPPER) + 0.02F);
      way = new Vector3f(tip).sub(root);
      if (way.lengthSquared() < 1.0E-6F) {
         way.set(0, 1, 0);
      }
      way.normalize();
      float along = (UPPER * UPPER - FORE * FORE + d * d) / (2 * d), off = (float)Math.sqrt(Math.max(0, UPPER * UPPER - along * along));
      Vector3f up = new Vector3f(pole).sub(new Vector3f(way).mul(pole.dot(way)));
      if (up.lengthSquared() < 1.0E-5F) {
         up.set(0, -1, 0);
      }
      up.normalize();
      Vector3f elbow = new Vector3f(root).add(new Vector3f(way).mul(along)).add(new Vector3f(up).mul(off));
      // shoulder joint and upper arm
      float l = m.stand(root, elbow, up);
      m.box(-1.25F, -1, -1.25F, 1.25F, 1.2F, 1.25F, 1, Mech.DARK);
      m.box(-0.75F, 0.8F, -0.75F, 0.75F, l - 0.6F, 0.75F, 0.8F, Mech.STEEL);
      m.box(-1, 2, -1.15F, 1, l * 0.72F, 1.15F, 0.8F, paint.main());
      m.lamp(-0.35F, 2.6F, 1.0F, 0.35F, l * 0.6F, 1.25F, paint.glow(), 0.8F * pulse);
      m.pop();
      // forearm, thinner to the wrist
      l = m.stand(elbow, tip, up);
      float wrist = Math.max(2, l - 2.6F);
      m.box(-1.2F, -1.2F, -1.2F, 1.2F, 1.2F, 1.2F, 1, Mech.DARK);
      m.lamp(-1.3F, -0.5F, -0.5F, 1.3F, 0.5F, 0.5F, paint.glow(), pulse);
      m.box(-0.8F, 0.9F, -0.8F, 0.8F, wrist, 0.8F, 0.62F, Mech.STEEL);
      m.box(-0.95F, 1.6F, -1.05F, 0.95F, wrist * 0.62F, 1.05F, 0.75F, paint.trim());
      m.box(-0.9F, wrist - 0.6F, -0.9F, 0.9F, wrist + 0.4F, 0.9F, 1, Mech.DARK);
      // three prongs
      for (int i = 0; i < 3; i++) {
         m.pose().pushPose();
         m.pose().translate(0, (wrist + 0.2F) / 16, 0);
         m.pose().mulPose(Axis.YP.rotationDegrees(i * 120));
         m.pose().translate(0, 0, 0.65F / 16);
         m.pose().mulPose(Axis.XP.rotation(0.75F * grip));
         m.box(-0.38F, 0, -0.38F, 0.38F, 1.5F, 0.38F, 0.85F, Mech.STEEL);
         m.pose().translate(0, 1.4F / 16, 0);
         m.pose().mulPose(Axis.XP.rotation(-0.35F - 0.75F * grip));
         m.box(-0.3F, 0, -0.32F, 0.3F, 1.9F, 0.32F, 0.15F, 0xFFD6DCE4);
         m.pose().popPose();
      }
      m.lamp(-0.35F, wrist + 0.3F, -0.35F, 0.35F, wrist + 0.8F, 0.35F, paint.glow(), pulse);
      m.pop();
      // the ram that bends the elbow
      Vector3f a = new Vector3f(root).lerp(elbow, 0.3F).add(new Vector3f(up).mul(-0.095F)), b = new Vector3f(elbow).lerp(tip, 0.3F).add(new Vector3f(up).mul(-0.08F));
      m.piston(a, b, up, UPPER * 16 * 0.42F, 0.42F);
   }

   /** The wearer's own view: the same arms, hung on a body that is not drawn. */
   static void own(PoseStack pose, MultiBufferSource buffers, Player p, HumanoidModel<?> body, float partial) {
      Vec3 cam = Minecraft.getInstance().gameRenderer.getMainCamera().getPosition(), at = p.getPosition(partial).subtract(cam);
      pose.pushPose();
      pose.translate(at.x, at.y + GoliathLook.lift(p, partial), at.z);
      pose.scale(p.getScale(), p.getScale(), p.getScale());
      pose.mulPose(Axis.YP.rotationDegrees(180 - Mth.rotLerp(partial, p.yBodyRotO, p.yBodyRot)));
      pose.scale(-0.9375F, -0.9375F, 0.9375F);
      pose.translate(0, -1.501F, 0);
      int light = Minecraft.getInstance().getEntityRenderDispatcher().getPackedLightCoords(p, partial);
      body.body.xRot = body.body.yRot = body.body.zRot = 0;
      body.body.setPos(0, 0, 0);
      for (int side = -1; side <= 1; side += 2) {          // nobody posed these: the game doesn't draw your body from inside
         var arm = side < 0 ? body.rightArm : body.leftArm;
         arm.setPos(side * 5, 2, 0);
         arm.setRotation(-0.55F - 0.4F * Mth.clamp(p.getViewXRot(partial) / -60, -1, 1), 0, 0);
      }
      draw(pose, buffers, light, p, body, partial, p.tickCount + partial);
      GoliathLook.draw(pose, buffers, light, p, body, partial, p.tickCount + partial, true);
      pose.popPose();
   }
}
