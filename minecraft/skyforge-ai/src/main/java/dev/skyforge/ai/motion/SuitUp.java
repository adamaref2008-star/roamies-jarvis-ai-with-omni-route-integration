package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.Draw;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.deploy.PieceEntity;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;

/**
 * The machine putting a suit on someone: each piece arrives as loose plates that turn, slot in one after another and
 * are welded down. When the helmet is on, light runs up the finished suit.
 */
public final class SuitUp<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   /** Ticks a piece takes; the server hands it over when they are up. */
   public static final int TRAVEL = 27, GAP = 30;
   private static final int SURGE = 26;

   private static final class State {
      ItemStack piece = ItemStack.EMPTY;
      int age, seen;
      int surge = 100;
      boolean busy;
   }

   private static final Map<Integer, State> ALL = new HashMap<>();

   public SuitUp(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   private static boolean deploying(Player p) {
      PosePayload pose = ClientState.POSES.get(p.getId());
      return pose != null && pose.has(PosePayload.DEPLOYING);
   }

   /** A piece on its way to someone in a machine is shown by us, so its own picture is left out. */
   public static boolean takes(PieceEntity e) {
      for (Player p : e.level().players()) {
         if (deploying(p) && p.distanceToSqr(e) < 9) {
            State s = ALL.computeIfAbsent(p.getId(), k -> new State());
            s.piece = e.getItem();
            s.age = e.tickCount;
            s.seen = p.tickCount;
            return true;
         }
      }
      return false;
   }

   /** The designed suit whose plates are on their way to this player, or null. */
   public static Blueprint arriving(Player p) {
      State s = ALL.get(p.getId());
      return s != null && p.tickCount - s.seen < 5 && s.piece.getItem() instanceof SuitArmorItem a ? Forge.of(a.suit) : null;
   }

   /** Pieces welded on by a machine are simply there; they don't grow in afterwards. */
   public static boolean welded(net.minecraft.world.entity.Entity e) {
      State s = ALL.get(e.getId());
      return s != null && (s.busy || s.surge < SURGE);
   }

   /** Whoever is having a suit put on while standing on this block. */
   public static Player inside(net.minecraft.core.BlockPos at, net.minecraft.world.level.Level level) {
      for (Player p : level.players()) {
         if (p.blockPosition().equals(at) && deploying(p)) {
            return p;
         }
      }
      return null;
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         State s = ALL.get(p.getId());
         boolean busy = deploying(p);
         if (s == null) {
            continue;
         }
         s.surge++;
         if (s.busy && !busy && SuitHelper.worn(p, EquipmentSlot.HEAD) != null) {
            s.surge = 0;
         }
         s.busy = busy;
         Blueprint b = s.piece.getItem() instanceof SuitArmorItem a ? Forge.of(a.suit) : null;
         if (busy && b != null && b.flagship && p.tickCount - s.seen < 3 && s.age > 9 && s.age % 3 == 1) {
            mc.level.playLocalSound(p.getX(), p.getY() + 1, p.getZ(), net.minecraft.sounds.SoundEvents.IRON_TRAPDOOR_CLOSE, net.minecraft.sounds.SoundSource.PLAYERS, 0.45F, 1.3F + s.age * 0.02F, false);
         }
         if (s.surge == 0 && b != null && b.flagship) {
            Shots.ring(p.position().add(0, 0.1, 0), new net.minecraft.world.phys.Vec3(0, 1, 0), b.glow, 0.3F, 3.4F, 14);
            mc.level.playLocalSound(p.getX(), p.getY() + 1, p.getZ(), net.minecraft.sounds.SoundEvents.BEACON_POWER_SELECT, net.minecraft.sounds.SoundSource.PLAYERS, 1, 0.8F, false);
         }
         if (busy && p.tickCount - s.seen < 3 && s.age > 6 && s.age % 3 == 0) {
            // weld sparks where the plates are going in
            double h = height(p.getEquipmentSlotForItem(s.piece)), a = p.getRandom().nextDouble() * Math.PI * 2;
            for (int i = 0; i < 5; i++) {
               mc.level.addParticle(ParticleTypes.ELECTRIC_SPARK, p.getX() + Math.cos(a) * 0.3, p.getY() + h, p.getZ() + Math.sin(a) * 0.3,
                  Math.cos(a) * 0.6 + p.getRandom().nextGaussian() * 0.2, 0.2 + p.getRandom().nextGaussian() * 0.2, Math.sin(a) * 0.6 + p.getRandom().nextGaussian() * 0.2);
            }
         }
      }
   }

   static void clear() {
      ALL.clear();
   }

   private static double height(EquipmentSlot slot) {
      return switch (slot) {
         case HEAD -> 1.65;
         case CHEST -> 1.2;
         case LEGS -> 0.65;
         default -> 0.15;
      };
   }

   @SuppressWarnings("unchecked")
   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      State s = e instanceof Player ? ALL.get(e.getId()) : null;
      if (s == null) {
         return;
      }
      if (s.surge < SURGE) {
         float t = (s.surge + partial) / SURGE;
         VertexConsumer vc = Gfx.energy(buffers);
         int rgb = Motion.color(e);
         for (int i = 0; i < 3; i++) {
            float k = t * 1.35F - i * 0.13F;
            if (k > 0 && k < 1) {
               pose.pushPose();
               pose.translate(0, 1.5F - k * 2, 0);
               pose.mulPose(Axis.XP.rotationDegrees(90));
               Draw.ring(vc, pose, 0.44F, 0.5F, 28, 0, 1, rgb, (1 - k) * (0.9F - i * 0.25F));
               pose.popPose();
            }
         }
         return;
      }
      if (!s.busy || !(s.piece.getItem() instanceof SuitArmorItem armor) || e.tickCount - s.seen > 2) {
         return;
      }
      EquipmentSlot slot = armor.getEquipmentSlot();
      float t = Mth.clamp((s.age + partial) / TRAVEL, 0, 1);
      SuitModel m = SuitRender.model(armor.suit, slot, e);
      getParentModel().copyPropertiesTo((HumanoidModel<T>)(HumanoidModel<?>)m);
      m.showOnly(slot);
      var paint = SuitArmorItem.texture(armor.suit, SuitArmorItem.paint(s.piece), false);
      Blueprint b = Forge.of(armor.suit);
      boolean storm = b != null && b.flagship;
      float reach = storm ? 4.5F : 1.5F;
      // the flagship's come from far out and lock on one after the other
      Plates.Way way = storm ? order -> (t - order * 0.6F) / 0.36F : order -> (t * 1.55F - order * 0.55F) / 0.92F;
      Plates.draw(m, pose, buffers.getBuffer(Gfx.clearCoat() ? SuitTypes.coat(paint) : RenderType.armorCutoutNoCull(paint)), light, -1, reach, way, null);
      VertexConsumer vc = Gfx.energy(buffers);
      int[] left = {5};
      Plates.draw(m, pose, new Nothing(), light, -1, reach, way, (order, in, at, x, y, z) -> {
         if (in > 0.86F && in < 1 && left[0]-- > 0) {
            at.pushPose();
            at.translate(x, y, z);
            float k = 1 - (in - 0.86F) / 0.14F;
            Draw.orb(vc, at, 0.05F + 0.09F * k, 0xFFC07A, 0.9F * k);
            Draw.orb(vc, at, 0.03F + 0.04F * k, 0xFFFFFF, k);
            at.popPose();
         }
      });
   }

   /** Somewhere to draw what only needs to be walked through. */
   static final class Nothing implements VertexConsumer {
      @Override public VertexConsumer addVertex(float x, float y, float z) { return this; }
      @Override public VertexConsumer setColor(int r, int g, int b, int a) { return this; }
      @Override public VertexConsumer setUv(float u, float v) { return this; }
      @Override public VertexConsumer setUv1(int u, int v) { return this; }
      @Override public VertexConsumer setUv2(int u, int v) { return this; }
      @Override public VertexConsumer setNormal(float x, float y, float z) { return this; }
   }
}
