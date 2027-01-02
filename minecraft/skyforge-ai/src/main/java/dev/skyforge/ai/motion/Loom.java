package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.NanoBody;
import dev.skyforge.client.Draw;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * How a nano suit comes and goes. Threads of light run out of the reactor and round the body, and the suit is woven behind them;
 * folding away is the same thing backwards, ending in the reactor on the chest.
 */
public final class Loom<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   private static final int FRAMES = 10, WEAVE = 22, FOLD = 15, ALL_OFF = 25;
   static final int ALL_ON = 40;

   private static final class State {
      final Suit[] worn = new Suit[4], ghost = new Suit[4];
      final int[] since = {-1000, -1000, -1000, -1000}, gone = {-1000, -1000, -1000, -1000};
      boolean known, seed;
      int seedSince = -1000;
   }

   private static final Map<Integer, State> ALL = new HashMap<>();
   private static ModelPart leaf;

   public Loom(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   static void clear() {
      ALL.clear();
   }

   /** Ticks into a nano suit coming on, a few past the end as well; -1 when none is. */
   static float on(Player p, float partial) {
      State s = ALL.get(p.getId());
      float t = s == null ? -1 : p.tickCount - s.since[EquipmentSlot.CHEST.getIndex()] + partial;
      return t < 0 || t > ALL_ON + 8 || s.worn[EquipmentSlot.CHEST.getIndex()] == null ? -1 : t;
   }

   /** The same for one on its way back into the reactor. */
   static float off(Player p, float partial) {
      State s = ALL.get(p.getId());
      float t = s == null || s.worn[EquipmentSlot.CHEST.getIndex()] != null ? -1 : p.tickCount - s.gone[EquipmentSlot.CHEST.getIndex()] + partial;
      return t < 0 || t > ALL_OFF + 7 ? -1 : t;
   }

   private static int wait(EquipmentSlot slot) {
      return switch (slot) {
         case CHEST -> 0;
         case LEGS -> 9;
         case HEAD -> 14;
         default -> 17;
      };
   }

   private static int leave(EquipmentSlot slot) {
      return switch (slot) {
         case CHEST -> 9;
         case LEGS -> 5;
         default -> 0;
      };
   }

   /** Notices a change the moment anyone asks, so there is never one frame of a finished suit first. */
   private static State look(Player p) {
      State s = ALL.computeIfAbsent(p.getId(), k -> new State());
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         int i = slot.getIndex();
         Suit now = SuitHelper.worn(p, slot);
         now = now != null && now.nano() ? now : null;
         if (now != s.worn[i]) {
            if (s.known) {
               if (now != null) {
                  s.since[i] = p.tickCount;
                  s.ghost[i] = null;
               } else {
                  s.ghost[i] = s.worn[i];
                  s.gone[i] = p.tickCount;
               }
            }
            s.worn[i] = now;
         }
      }
      boolean seed = p.getItemBySlot(EquipmentSlot.CHEST).getItem() instanceof NovaSeedItem
         || SuitHelper.worn(p, EquipmentSlot.CHEST) == null && dev.skyforge.ai.heart.Heart.get(p).getItem() instanceof NovaSeedItem;
      if (seed != s.seed) {
         s.seed = seed;
         s.seedSince = s.known ? p.tickCount : -1000;
      }
      s.known = true;
      return s;
   }

   /** Which picture of the half-woven suit to show, or -1 for the finished one. */
   public static int frame(Player p, EquipmentSlot slot) {
      int age = p.tickCount - look(p).since[slot.getIndex()] - wait(slot);
      return age >= WEAVE || age < -wait(slot) ? -1 : Mth.clamp(age * FRAMES / WEAVE, 0, FRAMES - 1);
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         State s = look(p);
         int chest = EquipmentSlot.CHEST.getIndex(), on = p.tickCount - s.since[chest], off = p.tickCount - s.gone[chest];
         if (on >= 0 && on < ALL_ON && on % 5 == 0) {
            mc.level.playLocalSound(p.getX(), p.getY() + 1, p.getZ(), SoundEvents.AMETHYST_BLOCK_CHIME, SoundSource.PLAYERS, 0.7F, 0.7F + on * 0.025F, false);
         }
         if (on == ALL_ON) {
            Shots.ring(p.position().add(0, 0.1, 0), new Vec3(0, 1, 0), Motion.color(p), 0.3F, 2.2F, 10);
         }
         if (s.ghost[chest] != null && off >= 0 && off < ALL_OFF && off % 5 == 0) {
            mc.level.playLocalSound(p.getX(), p.getY() + 1, p.getZ(), SoundEvents.AMETHYST_BLOCK_CHIME, SoundSource.PLAYERS, 0.7F, 1.6F - off * 0.03F, false);
         }
         if (s.seed && (p.tickCount - s.seedSince == 1 && s.ghost[chest] == null || s.ghost[chest] != null && off == ALL_OFF)) {
            mc.level.playLocalSound(p.getX(), p.getY() + 1, p.getZ(), SoundEvents.VAULT_INSERT_ITEM, SoundSource.PLAYERS, 0.8F, 1.3F, false);
         }
      }
   }

   /** The light of the core: a slim upright crystal, four leaves of light round it and a few motes on a crossing path. */
   public static void light(VertexConsumer vc, PoseStack pose, float size, float turn, float open, int inner, int outer, float alpha) {
      float beat = 1 + 0.06F * Mth.sin(turn * 5);
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.mulPose(Axis.ZP.rotation(Mth.HALF_PI * i + Mth.PI / 4));
         Vec3 from = new Vec3(0, size * 0.3F * open, 0), mid = new Vec3(0, size * 0.62F * open, 0), to = new Vec3(0, size * (0.35F + 0.75F * open), 0);
         Draw.beam(vc, pose, from, mid, size * 0.11F, inner, alpha * 0.75F);
         Draw.beam(vc, pose, mid, to, size * 0.055F, outer, alpha * 0.8F);
         pose.popPose();
      }
      Draw.crystal(vc, pose, size * 0.24F, size * 0.62F * beat, turn, inner, alpha);
      Draw.orb(vc, pose, size * 0.2F * beat, 0xFFFFFF, alpha * 0.6F);
      for (int i = 0; i < 6; i++) {
         float a = turn * 1.6F + i * Mth.TWO_PI / 6;
         pose.pushPose();
         pose.translate(Mth.sin(a) * size * 0.95F * open, Mth.sin(a * 2) * size * 0.5F * open, -0.01F);
         Draw.orb(vc, pose, size * 0.055F, outer, alpha * 0.7F);
         pose.popPose();
      }
   }

   @SuppressWarnings("unchecked")
   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      if (!(e instanceof Player p) || e.isInvisible()) {
         return;
      }
      State s = look(p);
      M body = getParentModel();
      int chest = EquipmentSlot.CHEST.getIndex();
      float on = p.tickCount - s.since[chest] + partial, off = s.ghost[chest] == null ? 1000 : p.tickCount - s.gone[chest] + partial;
      if (SuitHelper.worn(p, EquipmentSlot.CHEST) == null && !dev.skyforge.ai.heart.Heart.get(p).isEmpty()) {
         int tier = dev.skyforge.ai.heart.Heart.get(p).getItem() instanceof dev.skyforge.power.CoreItem c ? c.tier : 3;
         int glow = tier == 1 ? 0xFFA04A : tier == 2 ? 0x58E0FF : tier == 3 ? 0x9FD4FF : 0xD8A0FF;
         pose.pushPose();
         body.body.translateAndRotate(pose);
         pose.translate(0, 3.5F / 16, (p.getItemBySlot(EquipmentSlot.CHEST).isEmpty() ? -2.35F : -3.3F) / 16);
         var spec = dev.skyforge.ai.forge.Forge.core(dev.skyforge.ai.heart.Heart.get(p));
         if (spec != null && spec.shaped()) {
            pose.mulPose(Axis.XP.rotationDegrees(180));
            CoreLook.frame(pose, buffers, light, spec, 0.11F, 0xFFD2DAE4);
            pose.translate(0, 0, 0.012F);
            CoreLook.light(pose, Gfx.energy(buffers), spec, 0.11F, age, 1);
         } else {
            light(Gfx.energy(buffers), pose, 0.1F, age * 0.05F, 1, 0xFFFFFF, glow, 0.9F);
         }
         pose.popPose();
      }
      if (s.seed) {
         if (!shaped(p)) {
            seat(pose, buffers, light, body.body, Math.min(p.tickCount - s.seedSince + partial, 1000), off, age);
         }
      } else if (on >= 0 && on < 22 && dev.skyforge.ai.heart.Heart.get(p).getItem() instanceof NovaSeedItem) {
         if (!shaped(p)) {
            seat(pose, buffers, light, body.body, 1000, on < 12 ? 0 : ALL_OFF + (on - 12) * 0.6F, age);           // it opens, and the suit comes out of it
         }
      }
      // the core flares as it lets the suit go, and again when it has it back
      float flare = on >= 0 && on < 16 ? Mth.sin(on / 16 * Mth.PI) : off > ALL_OFF - 7 && off < ALL_OFF + 6 ? Mth.sin((off - ALL_OFF + 7) / 13 * Mth.PI) : 0;
      if (flare > 0) {
         int rgb = on >= 0 && on < 16 ? Motion.color(e) : 0x9FD4FF;
         pose.pushPose();
         body.body.translateAndRotate(pose);
         pose.translate(0, 3.6F / 16, -3.1F / 16);
         light(Gfx.energy(buffers), pose, 0.1F + 0.2F * flare, age * 0.09F, 1, 0xFFFFFF, rgb, flare);
         pose.popPose();
      }
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         int i = slot.getIndex();
         float gone = p.tickCount - s.gone[i] + partial;
         if (s.ghost[i] == null) {
            continue;
         }
         if (gone >= ALL_OFF || gone < 0) {
            s.ghost[i] = null;
            continue;
         }
         gone -= leave(slot);
         if (gone >= FOLD || !(p.getItemBySlot(slot).isEmpty() || p.getItemBySlot(slot).getItem() instanceof NovaSeedItem)) {
            continue;
         }
         SuitModel m = SuitRender.model(s.ghost[i], slot, e);
         body.copyPropertiesTo((HumanoidModel<T>)(HumanoidModel<?>)m);
         m.showOnly(slot);
         String name = s.ghost[i].id + (gone < 0 ? "" : "_reveal" + Mth.clamp(FRAMES - 1 - (int)(gone * FRAMES / FOLD), 0, FRAMES - 1));
         m.renderToBuffer(pose, buffers.getBuffer(RenderType.armorCutoutNoCull(SuitArmorItem.file(name))), light, OverlayTexture.NO_OVERLAY);
         m.renderToBuffer(pose, buffers.getBuffer(SuitTypes.glow(SuitArmorItem.file(name + "_glow"))), LightTexture.FULL_BRIGHT, OverlayTexture.NO_OVERLAY);
      }
      if (on >= 0 && on < ALL_ON) {
         Liquid.weave(pose, buffers, light, body, on, Motion.color(e), age);
         Liquid.motes(pose, buffers, light, on, age, false);
         threads(pose, Gfx.energy(buffers), body, on, Motion.color(e), age);
      } else if (off < ALL_OFF) {
         Liquid.weave(pose, buffers, light, body, (1 - off / ALL_OFF) * ALL_ON, 0x9FD4FF, age);
         Liquid.motes(pose, buffers, light, off * 1.35F, age, true);
         threads(pose, Gfx.energy(buffers), body, (1 - off / ALL_OFF) * ALL_ON, 0x9FD4FF, age);
      } else {
         Liquid.draw(pose, buffers, light, body, p, partial, age);
      }
   }

   /** The reactor by itself on the chest. Its four studs slide apart when it is put there and make room for a suit coming home. */
   /** A core with a body of its own needs no studs to hold it. */
   private static boolean shaped(net.minecraft.world.entity.player.Player p) {
      var spec = dev.skyforge.ai.forge.Forge.core(dev.skyforge.ai.heart.Heart.get(p));
      return spec != null && spec.shaped();
   }

   private static void seat(PoseStack pose, MultiBufferSource buffers, int light, ModelPart torso, float since, float off, float time) {
      if (leaf == null) {
         leaf = NanoBody.leaf();
      }
      float open = Mth.clamp(since / 9, 0, 1);
      open = 1 - (1 - open) * (1 - open);
      if (off < ALL_OFF + 6) {
         open = off < ALL_OFF ? 1.35F : 1 + 0.35F * (1 - (off - ALL_OFF) / 6);
      }
      open += 0.04F * Mth.sin(time * 0.08F);
      pose.pushPose();
      torso.translateAndRotate(pose);
      pose.translate(0, 3.7F / 16, -2.45F / 16);
      VertexConsumer vc = buffers.getBuffer(RenderType.entityCutoutNoCull(SuitArmorItem.file("nova")));
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.translate(((i & 1) == 0 ? -1.75F : 1.75F) * open / 16, ((i & 2) == 0 ? -1.5F : 1.5F) * open / 16, 0);
         pose.translate(-1.75F / 16, -1.5F / 16, 0);
         leaf.render(pose, vc, light, OverlayTexture.NO_OVERLAY);
         pose.popPose();
      }
      pose.popPose();
   }

   private static void threads(PoseStack pose, VertexConsumer vc, HumanoidModel<?> m, float t, int rgb, float time) {
      for (int k = 0; k < 2; k++) {
         float phase = k * Mth.PI;
         helix(pose, vc, m.body, 0, 3.5F, 12, 4.7F, 3, 1.6F, t / 16, phase, rgb, time);
         helix(pose, vc, m.body, 0, 3.5F, -0.5F, 4.7F, 3, 0.8F, t / 12, phase, rgb, time);
         helix(pose, vc, m.rightArm, -1, -2, 10.5F, 2.9F, 2.9F, 2.2F, (t - 3) / 18, phase, rgb, time);
         helix(pose, vc, m.leftArm, 1, -2, 10.5F, 2.9F, 2.9F, -2.2F, (t - 3) / 18, phase, rgb, time);
         helix(pose, vc, m.rightLeg, 0, 0, 12, 2.8F, 2.8F, 2.4F, (t - 11) / 24, phase, rgb, time);
         helix(pose, vc, m.leftLeg, 0, 0, 12, 2.8F, 2.8F, -2.4F, (t - 11) / 24, phase, rgb, time);
         helix(pose, vc, m.head, 0, 0, -8.6F, 5, 5, 1.6F, (t - 14) / 20, phase, rgb, time);
      }
   }

   /** One thread round one part, bright at its needle and fading behind it. */
   private static void helix(PoseStack pose, VertexConsumer vc, ModelPart part, float x, float from, float to, float rx, float rz, float turns, float at, float phase, int rgb, float time) {
      if (at <= 0 || at >= 1.45F) {
         return;
      }
      pose.pushPose();
      part.translateAndRotate(pose);
      Vec3 last = null;
      float back = Math.max(0, at - 0.45F), front = Math.min(1, at);
      int n = 14;
      for (int i = 0; i <= n; i++) {
         float t = Mth.lerp(i / (float)n, back, front), a = phase - Mth.HALF_PI + t * turns * Mth.TWO_PI;
         Vec3 now = new Vec3((x + Mth.cos(a) * rx) / 16, Mth.lerp(t, from, to) / 16, Mth.sin(a) * rz / 16);
         if (last != null) {
            float k = i / (float)n;
            Draw.beam(vc, pose, last, now, 0.004F + 0.009F * k, rgb, 0.25F + 0.7F * k);
         }
         last = now;
      }
      if (at < 1 && last != null) {
         pose.translate(last.x, last.y, last.z);
         Draw.orb(vc, pose, 0.05F, rgb, 0.9F);
         Draw.orb(vc, pose, 0.022F, 0xFFFFFF, 1);
      }
      pose.popPose();
   }
}
