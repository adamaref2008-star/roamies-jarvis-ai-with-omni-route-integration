package dev.skyforge.ai.gear;

import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** The things held in the hand. */
final class Tools {
   /** A little better than diamond. */
   static final net.minecraft.world.item.Tier HARDSTEEL = new net.neoforged.neoforge.common.SimpleTier(net.minecraft.tags.BlockTags.INCORRECT_FOR_DIAMOND_TOOL, 1800, 8.6F, 3.4F, 14,
      () -> net.minecraft.world.item.crafting.Ingredient.of(net.minecraft.core.registries.BuiltInRegistries.ITEM.get(net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("skyforge", "hardsteel_ingot"))));

   private Tools() {
   }

   private abstract static class Used extends Item {
      private final String[] about;

      Used(Properties props, String... about) {
         super(props);
         this.about = about;
      }

      abstract boolean use(ServerPlayer p, ItemStack held, InteractionHand hand);

      @Override
      public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
         ItemStack held = player.getItemInHand(hand);
         return player instanceof ServerPlayer p && !use(p, held, hand) ? InteractionResultHolder.fail(held) : InteractionResultHolder.sidedSuccess(held, level.isClientSide);
      }

      @Override
      public void appendHoverText(ItemStack stack, TooltipContext context, List<Component> lines, TooltipFlag flag) {
         for (int i = 0; i < about.length; i++) {
            lines.add(Component.literal(about[i]).withStyle(i == about.length - 1 && i > 0 ? ChatFormatting.DARK_GRAY : ChatFormatting.GRAY));
         }
      }
   }

   static final class ModuleItem extends Used {
      private final Gear.Module module;

      ModuleItem(Gear.Module module, Properties props) {
         super(props, module.about(), "Use while wearing a suit to fit it");
         this.module = module;
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         return Gear.fit(p, held, module);
      }
   }

   static final class GuardCore extends Used {
      GuardCore(Properties props) {
         super(props, "Sends the suit you wear out to guard you", "It follows, shoots hostiles, and comes back at a touch");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         return Guard.send(p, held);
      }
   }

   static final class UpgradeKit extends Used {
      UpgradeKit(Properties props) {
         super(props, "Raises the suit you wear by one level, up to " + Gear.TOP, "Level 1 takes one kit, level 2 takes two, and so on");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         return Gear.upgrade(p, held);
      }
   }

   /** A glass phial and what is in it. */
   static final class Dose extends Used {
      private final java.util.function.Predicate<ServerPlayer> work;

      Dose(String about, java.util.function.Predicate<ServerPlayer> work, Properties props) {
         super(props, about);
         this.work = work;
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         if (!work.test(p)) {
            return false;
         }
         held.consume(1, p);
         p.getCooldowns().addCooldown(this, 20);
         return true;
      }
   }

   /** Heavy in the hand, heavier on the ground. */
   static final class Breaker extends Used {
      Breaker(Properties props) {
         super(props, "Use it to strike the ground and throw back everything near you");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         if (!p.onGround()) {
            PowerSystem.message(p, "Stand on the ground first");
            return false;
         }
         Running.pulse(p, 5, 8, 1.3);
         var under = p.serverLevel().getBlockState(p.getOnPos());
         p.serverLevel().sendParticles(new net.minecraft.core.particles.BlockParticleOption(net.minecraft.core.particles.ParticleTypes.BLOCK, under), p.getX(), p.getY() + 0.1, p.getZ(), 90, 1.8, 0.1, 1.8, 0.3);
         held.hurtAndBreak(3, p, LivingEntity.getSlotForHand(hand));
         p.getCooldowns().addCooldown(this, 80);
         p.swing(hand, true);
         return true;
      }

      @Override
      public boolean hurtEnemy(ItemStack stack, LivingEntity foe, LivingEntity by) {
         return true;
      }

      @Override
      public void postHurtEnemy(ItemStack stack, LivingEntity foe, LivingEntity by) {
         stack.hurtAndBreak(1, by, net.minecraft.world.entity.EquipmentSlot.MAINHAND);
      }

      @Override
      public int getEnchantmentValue() {
         return 12;
      }
   }

   static final class ServiceKey extends Used {
      ServiceKey(Properties props) {
         super(props, "Takes every module out of the suit you wear");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         return Gear.empty(p);
      }
   }

   /** Spare power in a can: nearly half a charge, and some of the heat gone. */
   static final class FieldCell extends Used {
      FieldCell(Properties props) {
         super(props, "Gives the suit you wear 40% power and cools it");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         Suit suit = SuitHelper.active(p);
         if (suit == null || !SuitHelper.powered(p)) {
            PowerSystem.message(p, "Needs a suit with a core in it");
            return false;
         }
         SuitData d = PowerSystem.data(p);
         int cap = SuitHelper.capacity(p, suit);
         if (d.energy(suit, cap) >= cap * 0.98F) {
            PowerSystem.message(p, "Power is already full");
            return false;
         }
         d.setEnergy(suit, d.energy(suit, cap) + cap * 0.4F, cap);
         d.heat = Math.max(0, d.heat - 30);
         held.consume(1, p);
         p.getCooldowns().addCooldown(this, 40);
         PowerSystem.sound(p, ModContent.CORE_ON.get(), 0.8F, 1.4F);
         PowerSystem.message(p, "Power " + Math.round(100 * d.energy(suit, cap) / cap) + "%");
         return true;
      }
   }

   /** A small pulse for when there is no suit about. */
   static final class WristEmitter extends Used {
      WristEmitter(Properties props) {
         super(props, "A small pulse shot that needs no suit");
      }

      @Override
      boolean use(ServerPlayer p, ItemStack held, InteractionHand hand) {
         Vec3 eye = p.getEyePosition(), look = p.getViewVector(1);
         HitResult hit = Running.look(p, 28);
         Vec3 side = Vec3.directionFromRotation(0, p.getYRot() + (hand == InteractionHand.MAIN_HAND ? 90 : -90)).scale(0.3);
         PowerSystem.broadcast(p, new BeamPayload(eye.add(look.scale(0.6)).add(side).add(0, -0.3, 0), hit.getLocation(), 0x7FE8FF, 0.08F, true));
         if (hit instanceof EntityHitResult e && e.getEntity() instanceof LivingEntity foe && Weapons.isTarget(p, foe)) {
            foe.hurt(p.damageSources().playerAttack(p), 5);
            foe.knockback(0.7, -look.x, -look.z);
         }
         held.hurtAndBreak(1, p, LivingEntity.getSlotForHand(hand));
         p.getCooldowns().addCooldown(this, 14);
         PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.6F, 1.4F);
         return true;
      }
   }
}
