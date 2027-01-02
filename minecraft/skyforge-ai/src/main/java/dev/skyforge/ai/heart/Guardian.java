package dev.skyforge.ai.heart;

import dev.skyforge.registry.ModContent;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.suit.SuitHelper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/** Falling a long way, or down to half your hearts, with no suit on: the nano suit closes by itself, any other comes flying. */
final class Guardian {
   /** Who has been hurt and was already looked after once. They have to get well before it counts again. */
   private static final Set<UUID> LOW = new HashSet<>(), FALLING = new HashSet<>();

   private Guardian() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            watch(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         LOW.remove(e.getEntity().getUUID());
         FALLING.remove(e.getEntity().getUUID());
      });
   }

   private static void watch(ServerPlayer p) {
      UUID id = p.getUUID();
      boolean low = p.isAlive() && p.getHealth() < p.getMaxHealth() * 0.5F, grounded = p.onGround() || p.isInWater();
      if (!low) {
         LOW.remove(id);
      }
      if (grounded) {
         FALLING.remove(id);
      }
      boolean bare = SuitHelper.active(p) == null || Jets.only(p);
      if (!p.isAlive() || p.isSpectator() || p.getAbilities().invulnerable || !bare || p.isPassenger() || Remote.on(p) || !FlightStyle.kept(p, FlightStyle.GUARDIAN)) {
         if (low) {
            LOW.add(id);                         // hurt with the suit on: taking it off is their own choice
         }
         return;
      }
      if (Calls.busy(p)) {
         cushion(p);
         return;
      }
      if (low && LOW.add(id)) {
         help(p, "You're hurt");
      } else if (!FALLING.contains(id) && falling(p)) {
         FALLING.add(id);
         help(p, "Falling");
      }
   }

   /** Going down fast, with a landing ahead that would really hurt. */
   private static boolean falling(ServerPlayer p) {
      if (p.onGround() || p.fallDistance < 4 || p.isFallFlying() || p.getAbilities().flying || p.hasEffect(MobEffects.SLOW_FALLING) || p.hasEffect(MobEffects.LEVITATION) || p.onClimbable()
         || PowerSystem.data(p).flying || p.getKnownMovement().y > -0.5) {
         return false;
      }
      BlockHitResult down = below(p, 320);
      return down.getType() == HitResult.Type.MISS || !p.level().getFluidState(down.getBlockPos()).is(FluidTags.WATER) && p.fallDistance + p.getY() - down.getLocation().y > 9;
   }

   private static BlockHitResult below(ServerPlayer p, double far) {
      Vec3 from = p.position();
      return p.level().clip(new ClipContext(from, from.add(0, -far, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, p));
   }

   /** The suit is on its way but the ground is nearer: its field slows the last few blocks. */
   private static void cushion(ServerPlayer p) {
      if (!p.onGround() && p.fallDistance > 3 && p.getKnownMovement().y < -0.5 && below(p, 7).getType() != HitResult.Type.MISS) {
         p.addEffect(new MobEffectInstance(MobEffects.SLOW_FALLING, 40, 0, true, false));
         Vec3 v = p.getKnownMovement();
         p.setDeltaMovement(v.x * 0.5, -0.1, v.z * 0.5);
         p.hurtMarked = true;
         p.fallDistance = 0;
      }
   }

   private static void help(ServerPlayer p, String why) {
      ItemStack heart = Heart.get(p), chest = p.getItemBySlot(EquipmentSlot.CHEST);
      boolean inside = heart.getItem() instanceof NovaSeedItem && !NovaSeedItem.contents(heart).isEmpty(), outside = chest.getItem() instanceof NovaSeedItem && !NovaSeedItem.contents(chest).isEmpty();
      if (inside || outside) {
         if (Jets.only(p)) {
            return;
         }
         if (inside) {
            Heart.nano(p);
         } else {
            NovaSeedItem.toggle(p);
         }
         if (SuitHelper.active(p) != null) {
            PowerSystem.message(p, why + ": nano suit on");
            if (!p.onGround() && p.fallDistance > 3 && SuitHelper.canFly(p) && below(p, 14).getType() == HitResult.Type.MISS) {
               p.fallDistance = 0;
               PowerSystem.setFlying(p, true);   // high up it catches you; low down the emergency jets do
            }
         }
      } else if (Calls.hurry(p)) {
         PowerSystem.message(p, why + ": your suit is coming");
         PowerSystem.sound(p, ModContent.SERVO.get(), 0.7F, 1.4F);
      }
   }
}
